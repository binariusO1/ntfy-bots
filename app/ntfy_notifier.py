import requests
from typing import Optional

class NtfyConfig:
    def __init__(self, topic: str, server_url: str = "https://ntfy.sh",
                 default_title: str = "Agent gieldowy", default_priority: int = 3,
                 default_tags: Optional[str] = None, rate_limit_seconds: int = 1800):
        self.topic = topic
        self.server_url = server_url
        self.default_title = default_title
        self.default_priority = default_priority
        self.default_tags = default_tags
        self.rate_limit_seconds = rate_limit_seconds

class NtfyNotifier:
    def __init__(self, config: NtfyConfig):
        self._config = config

    def _safe_header(self, value: str) -> str:
        return value.encode("latin-1", "ignore").decode("latin-1")

    def _build_headers(self, title: Optional[str] = None, priority: Optional[int] = None, tags: Optional[str] = None) -> dict:
        headers = {
            "Title": self._safe_header(title or self._config.default_title),
            "Priority": str(priority or self._config.default_priority),
        }
        if tags or self._config.default_tags:
            headers["Tags"] = self._safe_header(tags or self._config.default_tags)
        return headers

    def send(self, message: str, title: Optional[str] = None, priority: Optional[int] = None, tags: Optional[str] = None):
        url = f"{self._config.server_url}/{self._config.topic}"
        headers = self._build_headers(title=title, priority=priority, tags=tags)
        try:
            requests.post(url, data=message.encode("utf-8"), headers=headers, timeout=10)
        except Exception as e:
            print(f"Error sending notification: {e}")