from pathlib import Path
from locust import HttpUser, task, between
import random

IMAGE = Path(__file__).with_name("photo.jpg").read_bytes()

KNATIVE_HOST = (
    "hy-service-loc1v1.default.127.0.0.1.sslip.io"
)

class ThumbnailUser(HttpUser):
    # Each simulated user waits 0.1–0.3 seconds
    # between completed requests.
    wait_time = between(0.0, 0.0)

    # @task
    def create_thumbnail(self):
        with self.client.post(
            "/thumbnail?width=320&height=240",
            data=IMAGE,
            headers={
                "Host": KNATIVE_HOST,
                "Content-Type": "application/octet-stream",
            },
            name="POST /thumbnail",
            timeout=(5, 60),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Unexpected HTTP status: {response.status_code}"
                )
            elif not response.content:
                response.failure("Empty thumbnail response")

    @task
    def create_thumbnail_small_payload(self):
        random_number = random.randint(1, 100)
        with self.client.post(
            f"/thumbnail?query_no={random_number}",
            headers={
                "Host": KNATIVE_HOST,
                "Content-Type": "application/octet-stream",
            },
            name="POST /thumbnail",
            timeout=(5, 60),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Unexpected HTTP status: {response.status_code}"
                )
            elif not response.content:
                response.failure("Empty thumbnail response")