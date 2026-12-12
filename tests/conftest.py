import os
import tempfile

# Use a throw-away database for the API tests (set before app.main is imported).
os.environ.setdefault("TIMELINE_DB", os.path.join(tempfile.mkdtemp(), "test_timeline.db"))
