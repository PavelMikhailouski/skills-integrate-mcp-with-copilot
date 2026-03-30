# Mergington High School Activities API

A FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities
- Unregister from activities
- Persistent SQLite storage for activities and registrations
- Migration-based schema initialization

## Getting Started

1. Install the dependencies:

   ```
   pip install -r ../requirements.txt
   ```

2. Run the application:

   ```
   uvicorn app:app --reload
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                             |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister from an activity                                      |

## Database

The app uses a SQLite database stored at `src/data/school.db` by default.

- Override path with `DATABASE_PATH` environment variable.
- Seed data is loaded from `src/data/activities_seed.json` only when the activities table is empty.
- Migrations are tracked with SQLite `PRAGMA user_version`.

Current migration levels:

1. Version 1: `activities` and `registrations`
2. Version 2: `attendance` and `staff_role_assignments` (for upcoming features)

## Tests

Run persistence tests:

```bash
cd src
python -m unittest tests/test_persistence.py
```
