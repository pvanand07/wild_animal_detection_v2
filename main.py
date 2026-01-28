import cv2
import numpy as np
import onnxruntime as ort
import shutil
import os
import uuid

from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from database import init_db, get_session
from routers import events, notifications, wildlife, media, status, seed
from models import Event, Wildlife, EventMedia
from datetime import datetime
from sqlmodel import select
from typing import Optional


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize database
    init_db()
    
    # Auto-seed wildlife data if database is empty
    session = next(get_session())
    try:
        existing_wildlife = session.exec(select(Wildlife)).first()
        if not existing_wildlife:
            print("[STARTUP] No wildlife data found. Auto-seeding from JSON...")
            from routers.seed import _seed_wildlife
            seed_result = _seed_wildlife(session)
            print(f"[STARTUP] {seed_result}")
    except Exception as e:
        print(f"[STARTUP ERROR] Failed to auto-seed wildlife: {e}")
    finally:
        session.close()
    
    yield
    # Shutdown: (if needed in future)


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure static directory exists
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(events.router)
app.include_router(notifications.router)
app.include_router(wildlife.router)
app.include_router(media.router)
app.include_router(status.router)
app.include_router(seed.router)

MODEL_PATH = "best.onnx"


# ---------------- YOLO MODEL ---------------- #
class YOLO:
    def __init__(self, model_path):
        self.session = ort.InferenceSession(model_path)
        self.input_name = self.session.get_inputs()[0].name
        self.h, self.w = self.session.get_inputs()[0].shape[2:]

        self.conf = 0.50
        self.iou = 0.45

        self.classes = [
            "Zebra", "Lion", "Leopard", "Cheetah", "Tiger", "Bear", "Butterfly", 
            "Canary", "Crocodile", "Bull", "Camel", "Centipede", "Caterpillar", 
            "Duck", "Squirrel", "Spider", "Ladybug", "Elephant", "Horse", "Fox", 
            "Tortoise", "Frog", "Kangaroo", "Deer", "Eagle", "Monkey", "Snake", 
            "Owl", "Swan", "Goat", "Rabbit", "Giraffe", "Goose", "PolarBear", 
            "Raven", "Hippopotamus", "BrownBear", "Rhinoceros", "Woodpecker", 
            "Sheep", "Magpie", "Ostrich", "Jaguar", "Hedgehog", "Turkey", 
            "Raccoon", "Worm", "Harbor", "Panda", "RedPanda", "Otter", "Lynx", 
            "Scorpion", "Koala"
        ]
        np.random.seed(42) 
        self.colors = np.random.randint(0, 255, size=(len(self.classes), 3)).tolist()

    def preprocess(self, img):
        h0, w0 = img.shape[:2]
        scale = min(self.w / w0, self.h / h0)
        nw, nh = int(w0 * scale), int(h0 * scale)

        resized = cv2.resize(img, (nw, nh))
        canvas = np.full((self.h, self.w, 3), 114, dtype=np.uint8)
        canvas[:nh, :nw] = resized

        img = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        img = img.transpose(2, 0, 1).astype(np.float32) / 255.0
        img = np.expand_dims(img, 0)
        return img, scale

    def postprocess(self, output, scale):
        preds = output[0][0].transpose()
        boxes, scores, ids = [], [], []

        for p in preds:
            x,y,w,h = p[:4]
            cls_scores = p[4:]
            cid = int(np.argmax(cls_scores))
            score = cls_scores[cid]

            if score >= self.conf:
                x1 = (x - w/2) / scale
                y1 = (y - h/2) / scale
                x2 = (x + w/2) / scale
                y2 = (y + h/2) / scale
                boxes.append([float(x1),float(y1),float(x2),float(y2)])
                scores.append(float(score))
                ids.append(cid)

        results = []
        idxs = cv2.dnn.NMSBoxes(boxes, scores, self.conf, self.iou)
        if len(idxs) > 0:
            for i in idxs.flatten():
                results.append({
                    "class": self.classes[ids[i]],
                    "confidence": scores[i],
                    "box": boxes[i],
                    "id": ids[i]
                })
        return results

    def draw(self, img, detections):
        for d in detections:
            x1,y1,x2,y2 = map(int, d["box"])
            label = f"{d['class']} {d['confidence']:.2f}"
            color = self.colors[d["id"] % len(self.colors)]
            color = (int(color[0]), int(color[1]), int(color[2]))

            cv2.rectangle(img,(x1,y1),(x2,y2),color,2)
            cv2.putText(img,label,(x1,y1-10),
                        cv2.FONT_HERSHEY_SIMPLEX,0.6,color,2)
        return img


yolo = YOLO(MODEL_PATH)


# ---------------- DATABASE LOOKUP HELPER ---------------- #
def get_wildlife_id_by_detected_class(detected_class: str) -> Optional[str]:
    """
    Query database for wildlife entries matching detected_class.
    Returns the ID of the first match sorted alphabetically by scientificName.
    Returns None if no match found.
    """
    session = next(get_session())
    try:
        # Query all wildlife with matching detected_class, ordered by scientificName
        query = select(Wildlife).where(
            Wildlife.detected_class == detected_class
        ).order_by(Wildlife.scientificName)
        
        result = session.exec(query).first()
        
        if result:
            return result.id
        else:
            print(f"[WARNING] No wildlife found for detected_class: {detected_class}")
            return None
    except Exception as e:
        print(f"[ERROR] Failed to query wildlife by detected_class: {e}")
        return None
    finally:
        session.close()


# ---------------- FRAME SAVING FUNCTION ---------------- #
def save_frame_to_disk(img, event_id: str, frame_number: int) -> str:
    """Save an annotated frame to disk and return its URL path."""
    # Create event-specific directory
    media_dir = os.path.join("static", event_id)
    os.makedirs(media_dir, exist_ok=True)
    
    # Generate filename with zero-padded frame number
    filename = f"frame_{frame_number:04d}.jpg"
    filepath = os.path.join(media_dir, filename)
    
    # Save frame with specified quality
    cv2.imwrite(filepath, img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    
    # Return URL path
    return f"/static/{event_id}/{filename}"


# ---------------- CLASS TRACKING FOR EVENT GENERATION ---------------- #
# Track detected classes and their absence counts
# Dynamically initialize tracker for all YOLO classes
class_tracker = {}
for animal_class in [
    "Zebra", "Lion", "Leopard", "Cheetah", "Tiger", "Bear", "Butterfly", 
    "Canary", "Crocodile", "Bull", "Camel", "Centipede", "Caterpillar", 
    "Duck", "Squirrel", "Spider", "Ladybug", "Elephant", "Horse", "Fox", 
    "Tortoise", "Frog", "Kangaroo", "Deer", "Eagle", "Monkey", "Snake", 
    "Owl", "Swan", "Goat", "Rabbit", "Giraffe", "Goose", "PolarBear", 
    "Raven", "Hippopotamus", "BrownBear", "Rhinoceros", "Woodpecker", 
    "Sheep", "Magpie", "Ostrich", "Jaguar", "Hedgehog", "Turkey", 
    "Raccoon", "Worm", "Harbor", "Panda", "RedPanda", "Otter", "Lynx", 
    "Scorpion", "Koala"
]:
    class_tracker[animal_class] = {
        "absent_frames": 0, 
        "was_present": False, 
        "start_time": None,
        "event_id": None,
        "frame_count": 0,
        "saved_clips": []
    }

ABSENCE_THRESHOLD = 20  # Number of consecutive frames a class must be absent to trigger event
MAX_FRAMES_TO_SAVE = 100  # Maximum frames to save per detection session
JPEG_QUALITY = 85  # CV2 JPEG quality parameter


def create_disappearance_event(animal_class: str, start_time: datetime, end_time: datetime, 
                               event_id: str, saved_clips: list):
    """Create an event when an animal disappears from view and attach saved media."""
    session = next(get_session())
    try:
        # Query database for wildlife ID by detected class
        wildlife_id = get_wildlife_id_by_detected_class(animal_class)
        
        if not wildlife_id:
            print(f"[WARNING] No wildlife ID found for detected class: {animal_class}")
            return
        
        # Create event with pre-generated event_id
        event = Event(
            id=event_id,
            start_timestamp=start_time,
            end_timestamp=end_time,
            type="detection",
            severity="info",
            title=f"{animal_class.capitalize()} Left View",
            description=f"A {animal_class} was detected and then disappeared for {ABSENCE_THRESHOLD} consecutive frames. Captured {len(saved_clips)} frames.",
            camera="browser-camera",
            objectId=wildlife_id
        )
        session.add(event)
        
        # Create EventMedia record if we have saved clips
        if saved_clips:
            # First clip becomes thumbnail
            thumbnail = saved_clips[0]
            
            event_media = EventMedia(
                event_id=event_id,
                thumbnail=thumbnail,
                uploaded_at=datetime.utcnow()
            )
            event_media.set_clips(saved_clips)
            session.add(event_media)
            
            print(f"[EVENT] Created disappearance event for {animal_class} (ID: {event_id}) with {len(saved_clips)} frames")
        else:
            print(f"[EVENT] Created disappearance event for {animal_class} (ID: {event_id}) without media")
        
        session.commit()
    except Exception as e:
        print(f"[ERROR] Failed to create event: {e}")
        session.rollback()
    finally:
        session.close()


# ---------------- IMAGE UPLOAD ---------------- #
@app.post("/detect", response_class=HTMLResponse)
async def detect_image(file: UploadFile = File(...)):
    temp = f"temp_{file.filename}"
    with open(temp, "wb") as f:
        shutil.copyfileobj(file.file, f)

    img = cv2.imread(temp)
    tensor, scale = yolo.preprocess(img)
    output = yolo.session.run(None, {yolo.input_name: tensor})
    detections = yolo.postprocess(output, scale)

    img = yolo.draw(img, detections)

    name = f"output_{uuid.uuid4().hex}.jpg"
    path = f"static/{name}"
    cv2.imwrite(path, img)
    os.remove(temp)

    return f"""
    <h2>✅ Detection Result</h2>
    <p>Detected objects: {len(detections)}</p>
    <img src="/static/{name}" width="800"/>
    <pre>{detections}</pre>
    <br><a href="/">⬅ Back</a>
    """


# ---------------- BROWSER CAMERA FRAME ---------------- #
from fastapi import Request
from fastapi.responses import JSONResponse
import base64

@app.post("/detect-frame")
async def detect_frame(request: Request):
    data = await request.json()
    img_data = data.get("image")
    
    # Decode base64 image
    img_bytes = base64.b64decode(img_data.split(',')[1])
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    # Run inference
    tensor, scale = yolo.preprocess(img)
    output = yolo.session.run(None, {yolo.input_name: tensor})
    detections = yolo.postprocess(output, scale)
    
    # Track detected classes in this frame
    detected_classes = set(d["class"] for d in detections)
    current_time = datetime.utcnow()
    
    # Draw detections first (we'll save the annotated image)
    img = yolo.draw(img, detections)
    
    # Update tracker for each known class
    for animal_class in class_tracker.keys():
        if animal_class in detected_classes:
            # Class is present in this frame
            if not class_tracker[animal_class]["was_present"]:
                # First time seeing this animal, generate event ID and record start time
                class_tracker[animal_class]["event_id"] = str(uuid.uuid4())
                class_tracker[animal_class]["start_time"] = current_time
                class_tracker[animal_class]["frame_count"] = 0
                class_tracker[animal_class]["saved_clips"] = []
                print(f"[DETECTION START] {animal_class} detected, event_id: {class_tracker[animal_class]['event_id']}")
            
            # Save frame if under limit
            if class_tracker[animal_class]["frame_count"] < MAX_FRAMES_TO_SAVE:
                frame_url = save_frame_to_disk(
                    img.copy(), 
                    class_tracker[animal_class]["event_id"], 
                    class_tracker[animal_class]["frame_count"] + 1
                )
                class_tracker[animal_class]["saved_clips"].append(frame_url)
                class_tracker[animal_class]["frame_count"] += 1
            
            class_tracker[animal_class]["absent_frames"] = 0
            class_tracker[animal_class]["was_present"] = True
        else:
            # Class is not present in this frame
            if class_tracker[animal_class]["was_present"]:
                # It was present before, increment absence counter
                class_tracker[animal_class]["absent_frames"] += 1
                
                # Check if threshold reached
                if class_tracker[animal_class]["absent_frames"] == ABSENCE_THRESHOLD:
                    # Create event for disappearance with start and end timestamps
                    start_time = class_tracker[animal_class]["start_time"] or current_time
                    event_id = class_tracker[animal_class]["event_id"]
                    saved_clips = class_tracker[animal_class]["saved_clips"]
                    
                    create_disappearance_event(animal_class, start_time, current_time, event_id, saved_clips)
                    
                    # Reset tracking state
                    class_tracker[animal_class]["was_present"] = False
                    class_tracker[animal_class]["absent_frames"] = 0
                    class_tracker[animal_class]["start_time"] = None
                    class_tracker[animal_class]["event_id"] = None
                    class_tracker[animal_class]["frame_count"] = 0
                    class_tracker[animal_class]["saved_clips"] = []
    
    # Encode back to base64
    _, buffer = cv2.imencode('.jpg', img)
    img_base64 = base64.b64encode(buffer).decode('utf-8')
    
    return JSONResponse({
        "image": f"data:image/jpeg;base64,{img_base64}",
        "detections": detections
    })


@app.get("/", response_class=HTMLResponse)
def home():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)