# Migration Plan: Flask to Django

## Overview
Converting the current Flask NVR system to Django is feasible and offers several benefits, particularly the built-in Admin interface for managing cameras and users, and the powerful ORM (Database Object Relational Mapper).

## Key Components to Migrate

### 1. Project Structure
**Current (Flask)**:
- Flat structure (`app.py`, `managers/`, `static/`, `templates/`)

**Target (Django)**:
- `manage.py` (Entry point)
- `nvr_project/` (Settings, ASGI/WSGI config)
- `core/` (Main app)
  - `models.py` (Database schema)
  - `views.py` (Request handlers)
  - `urls.py` (Routing)
  - `consumers.py` (For WebSockets)

### 2. Database Layer
**Current**: Direct SQL or helper class in `database.py`.
**Django**: Django ORM (Object Relational Mapping).
- **Action**: Create Models in `models.py`:
  - `Camera` model (name, rtsp_url, status)
  - `Recording` model (path, size, duration, camera_link)
  - `User` model (Django's built-in Auth)

### 3. Streaming (Video Feed)
**Current**: `Response(generate(), mimetype='multipart/x-mixed-replace...')`
**Django**: `StreamingHttpResponse` class.
- The logic for OpenCV frame usage remains exactly the same.
- We will move the `generate()` generator function into a helper or view.

### 4. Real-time Communication (Socket.IO)
**Current**: `flask-socketio`.
**Django**: `Django Channels`.
- This is the biggest technical shift. We will need to set up an ASGI server (like Daphne or Uvicorn).
- Alternatively, we can keep using standard polling or Server-Sent Events (SSE) if we want to avoid the complexity of Redis/Channels, but Channels is the robust choice.

### 5. Routing
**Current**: `@app.route('/login')` decorators.
**Django**: Define standard paths in `urls.py`:
- `path('login/', views.login_view, name='login')`
- `path('stream/<int:camera_id>/', views.video_stream, name='stream')`

### 6. Templates
**Current**: Jinja2 (Flask default).
**Django**: Django Template Language (DTL).
- **Good news**: They are 90% identical.
- **Changes**: 
  - `url_for('static', filename='...')` becomes `{% static '...' %}`.
  - `url_for('function')` becomes `{% url 'name' %}`.

## Proposed Steps
1.  **Initialize Django Project**: Create the skeleton.
2.  **Port Models**: Define connection to existing DB or create new one.
3.  **Port Views**: Copy logic from `app.py` to `views.py` step-by-step.
4.  **Port Templates**: Move HTML files and fix template tags.
5.  **Test Streaming**: Ensure `StreamingHttpResponse` works.
6.  **Final Polish**: UI/CSS checks (layout fixes from previous session need to be preserved).

## Timeline Estimate
- **Setup & Models**: 1-2 hours
- **Views & Routing**: 2-3 hours
- **Template Conversion**: 1 hour
- **Streaming & Async**: 2-3 hours
- **Testing**: 1-2 hours

**Total**: ~1 day of dedicated work to have a feature-complete port.
