import os
from pathlib import Path


def default_url():
    resource = Path(__file__).with_name("api-url.txt")
    if resource.is_file():
        return resource.read_text(encoding="ascii").strip()
    return "http://localhost:8000"


class Config:
    API_URL = os.getenv(
        "TASK_PLANNER_API_URL",
        default_url(),
    )

    API_TIMEOUT = int(
        os.getenv(
            "TASK_PLANNER_API_TIMEOUT",
            "90" if API_URL.endswith(".onrender.com") else "10",
        )
    )
