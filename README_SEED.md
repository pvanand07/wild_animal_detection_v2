# Wildlife Seed Data

This document explains how to use the wildlife seed data functionality.

## Overview

The system automatically loads wildlife data for the 4 detected classes on startup:
- **Buffalo** (African Buffalo)
- **Elephant** (African Elephant)
- **Rhino** (Black Rhinoceros)
- **Zebra** (Plains Zebra)

## Seed Data File

The wildlife data is stored in `wildlife_seed_data.json` and includes:

### Wildlife Information
- Common and scientific names
- Detailed descriptions
- Habitat information
- Behavioral characteristics
- Safety information
- Conservation status (NT, EN, CR)
- Danger level
- Image URLs

### Wildlife Statistics
- Threat level (0-100)
- Proximity score
- Detection accuracy
- Conservation labels with color classes

## How It Works

### 1. Automatic Seeding on Startup

When the FastAPI application starts:
1. The database is initialized
2. System checks if wildlife data exists
3. If no wildlife data is found, it automatically loads from `wildlife_seed_data.json`
4. Wildlife entries and their statistics are created in the database

### 2. Manual Seeding via API

You can manually trigger seeding using the API endpoints:

```bash
# Seed only wildlife data
POST http://localhost:8000/seed/wildlife

# Seed all data (events, wildlife, notifications, status)
POST http://localhost:8000/seed/all
```

### 3. Data Structure

The JSON file contains two main sections:

```json
{
  "wildlife": [
    {
      "id": "wildlife-buffalo",
      "commonName": "African Buffalo",
      "scientificName": "Syncerus caffer",
      ...
    }
  ],
  "wildlife_stats": [
    {
      "wildlife_id": "wildlife-buffalo",
      "threatLevel": 90,
      ...
    }
  ]
}
```

## Conservation Status Codes

- **LC**: Least Concern
- **NT**: Near Threatened
- **VU**: Vulnerable
- **EN**: Endangered
- **CR**: Critically Endangered

## Detection Classes Mapping

The YOLO model detects these classes (from `main.py`):
```python
self.classes = ["buffalo", "elephant", "rhino", "zebra"]
```

Each detection corresponds to a wildlife entry in the database with ID format:
- `wildlife-buffalo`
- `wildlife-elephant`
- `wildlife-rhino`
- `wildlife-zebra`

## Customizing Seed Data

To modify the wildlife data:

1. Edit `wildlife_seed_data.json`
2. Update wildlife information or statistics
3. Restart the application or call the seed endpoint
4. Existing entries won't be overwritten (only missing data is added)

## Image Placeholders

The seed data references image URLs like `/static/wildlife/buffalo.jpg`. 

To add actual images:
```bash
mkdir -p static/wildlife
# Add your images: buffalo.jpg, elephant.jpg, rhino.jpg, zebra.jpg
```

## Database Tables

Seed data populates these tables:
- **wildlife**: Core animal information
- **wildlifestats**: Detection and threat statistics

## Troubleshooting

### Data not loading?
- Check if `wildlife_seed_data.json` exists in the correct location
- Check startup logs for error messages
- Verify JSON file is valid (use a JSON validator)

### Data already exists?
- Seed operations skip existing entries (by ID)
- To reset data, delete the database file: `wildlife.db`
- Restart the application

## API Response Examples

### Successful Seed
```json
{
  "message": "Seeded 4 wildlife entries and 4 stats from JSON",
  "wildlife_count": 4,
  "stats_count": 4
}
```

### Data Already Exists
```json
{
  "message": "Seeded 0 wildlife entries and 0 stats from JSON",
  "wildlife_count": 0,
  "stats_count": 0
}
```

