import os
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException

import app


class PersistenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "school_test.db"
        os.environ["DATABASE_PATH"] = str(self.db_path)
        app.initialize_database()

    def tearDown(self) -> None:
        if "DATABASE_PATH" in os.environ:
            del os.environ["DATABASE_PATH"]
        self.temp_dir.cleanup()

    def test_seed_data_is_loaded(self) -> None:
        activities = app.get_activities()
        self.assertIn("Chess Club", activities)
        self.assertGreaterEqual(len(activities["Chess Club"]["participants"]), 1)

    def test_signup_persists_after_reinitialize(self) -> None:
        email = "persisted.student@mergington.edu"
        app.signup_for_activity("Chess Club", email)

        # Simulate a restart by re-running initialization.
        app.initialize_database()

        activities = app.get_activities()
        self.assertIn(email, activities["Chess Club"]["participants"])

    def test_unregister_removes_registration(self) -> None:
        email = "remove.student@mergington.edu"
        app.signup_for_activity("Programming Class", email)
        app.unregister_from_activity("Programming Class", email)

        activities = app.get_activities()
        self.assertNotIn(email, activities["Programming Class"]["participants"])

    def test_duplicate_signup_rejected(self) -> None:
        email = "duplicate.student@mergington.edu"
        app.signup_for_activity("Gym Class", email)
        with self.assertRaises(HTTPException) as context:
            app.signup_for_activity("Gym Class", email)

        self.assertEqual(context.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
