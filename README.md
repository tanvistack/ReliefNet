# ReliefNet &mdash; Intelligent Emergency Resource Coordination System

ReliefNet is a tactical disaster response platform engineered to coordinate field inventory, match emergency demands with regional supply hubs, and compute hazard-penalized optimal dispatch corridors in real time.

---

## Key Features

- **Tactical Operations Dashboard**: Real-time telemetry monitoring, incident queue triage, and convoy status.
- **Penalty-Weighted Routing (Dijkstra)**: Road corridor hazard avoidance and dynamic travel cost optimization.
- **Resource & Depot Management**: Track stock utilization, capacity, and active allocations across supply hubs.
- **Machine Learning Incident Categorization**: Scikit-Learn TF-IDF classifier that auto-identifies disaster domains (Medical, Flood, Shelter, Fire, Rescue, Food/Water, Infrastructure).
- **Incident Reporting & Intake**: Officer field reporting with auto-generated incident codes and priority assignments.
- **Operator Authentication & Audit Trails**: Role-based access control with immutable action logs.

---

## Tech Stack

- **Backend**: Python 3.10+, Flask, SQLite3
- **Machine Learning**: Scikit-Learn, Joblib, NumPy
- **Frontend**: Vanilla CSS with modern tactical dark theme, Leaflet.js
- **Algorithms**: Priority Queue (Min Heap), Haversine Distance, Penalty-Weighted Dijkstra Shortest Path

---

## Quick Start

### 1. Prerequisites & Virtual Environment

Ensure you have Python 3.10+ installed.

```bash
# Clone the repository and enter the directory
cd ReliefNet

# Create and activate virtual environment
python -m venv .venv

# On Windows:
.\.venv\Scripts\activate

# On macOS/Linux:
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the Application

```bash
python app.py
```

Open your browser and navigate to:
```
http://localhost:5000/
```

### 4. Default Demonstration Credentials

- **Email**: `coordinator@reliefnet.org`
- **Password**: `ReliefCommand2026`

---

## Running Unit Tests

Run test discovery across all algorithms and matching systems:

```bash
python -m unittest discover tests
```

---

## Project Structure

```
ReliefNet/
├── algorithms/              # Haversine distance, resource matching, priority queues
├── data/                    # Training data and emergency datasets
├── database/                # SQLite database schemas and connectors
├── machine_learning/        # NLP emergency classifier and training pipeline
├── routes/                  # Modular blueprint routes
├── routing/                 # Graph definitions and routing heuristics
├── services/                # Business logic: allocation, matching, priority scoring
├── static/                  # CSS styling, tactical themes, and client JS
├── templates/               # Jinja2 templates (dashboard, map, matching, etc.)
├── tests/                   # Automated unit test suite
├── app.py                   # Main Flask application entrypoint
├── config.py                # Environment configuration classes
└── requirements.txt         # Project dependencies
```

## 📌 Important Project Files

- [Application Code](app.py)
- [Database Schema](schema.sql)
- [Database Manager](db.py)
- [Requirements](requirements.txt)
- [Output of ReliefNet](output_reliefnet.pdf)

## 🌍 Project Goal

The main goal of ReliefNet is to improve emergency resource coordination by providing a centralized platform for managing emergency requests, monitoring resource availability, and supporting faster decision-making during disaster situations.

---

## 👤 Developer

**Tanvi**

## 📄 Project Information

- Project Name: RELIEFNET
- Project Type: Mini Project
- Academic Year: 2026–2027
- Course: Bachelor of Computer Applications (BCA)
- Specialization: Artificial Intelligence and Data Science

---
## 📄 License

This project is developed for academic and educational purposes.


**RELIEFNET — Intelligent Emergency Resource Coordination System**
