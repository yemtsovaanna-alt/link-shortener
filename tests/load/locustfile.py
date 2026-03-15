import random
import string

from locust import HttpUser, between, task


def random_url():
    slug = "".join(random.choices(string.ascii_lowercase, k=8))
    return f"https://example.com/{slug}"


class AnonymousUser(HttpUser):
    weight = 80
    wait_time = between(0.5, 2)
    short_code: str | None = None

    @task(3)
    def create_link(self):
        resp = self.client.post("/links/shorten", json={"original_url": random_url()})
        if resp.status_code == 201:
            self.short_code = resp.json().get("short_code")

    @task(7)
    def redirect(self):
        if self.short_code:
            self.client.get(f"/links/{self.short_code}", allow_redirects=False)


class AuthenticatedUser(HttpUser):
    weight = 15
    wait_time = between(1, 3)
    token: str | None = None
    short_code: str | None = None

    def on_start(self):
        username = "loaduser_" + "".join(random.choices(string.digits, k=6))
        self.client.post("/auth/register", json={
            "username": username,
            "email": f"{username}@test.com",
            "password": "testpass123",
        })
        resp = self.client.post("/auth/login", json={
            "username": username,
            "password": "testpass123",
        })
        if resp.status_code == 200:
            self.token = resp.json().get("access_token")

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(2)
    def create_link(self):
        resp = self.client.post(
            "/links/shorten",
            json={"original_url": random_url()},
            headers=self._headers(),
        )
        if resp.status_code == 201:
            self.short_code = resp.json().get("short_code")

    @task(2)
    def update_link(self):
        if self.short_code:
            self.client.put(
                f"/links/{self.short_code}",
                json={"original_url": random_url()},
                headers=self._headers(),
            )

    @task(1)
    def delete_link(self):
        if self.short_code:
            self.client.delete(f"/links/{self.short_code}", headers=self._headers())
            self.short_code = None


class StatsUser(HttpUser):
    weight = 5
    wait_time = between(1, 4)
    short_code: str | None = None

    def on_start(self):
        resp = self.client.post("/links/shorten", json={"original_url": random_url()})
        if resp.status_code == 201:
            self.short_code = resp.json().get("short_code")

    @task(3)
    def get_stats(self):
        if self.short_code:
            self.client.get(f"/links/{self.short_code}/stats")

    @task(1)
    def search(self):
        self.client.get("/links/search", params={"original_url": random_url()})
