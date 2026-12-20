import json

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkRequest
from PySide6.QtWebSockets import QWebSocket

from client.core.worker import run_async


class RealtimeClient(QObject):
    event_received = Signal(dict)
    status_changed = Signal(bool)

    def __init__(self, auth, parent=None):
        super().__init__(parent)
        self.auth = auth
        self.socket = QWebSocket(parent=self)
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self._reconnect)
        self.closed = False
        self.delay = 1000
        self.socket.textMessageReceived.connect(self._on_message)
        self.socket.connected.connect(self._on_connected)
        self.socket.disconnected.connect(self._retry)
        self.socket.errorOccurred.connect(self._retry)

    def connect(self, _result=None):
        if self.closed or not self.auth.access_token:
            return
        url = QUrl(self.auth.api.base_url.rstrip("/") + "/ws")
        url.setScheme("wss" if url.scheme() == "https" else "ws")
        request = QNetworkRequest(url)
        request.setRawHeader(
            b"Authorization", f"Bearer {self.auth.access_token}".encode()
        )
        self.socket.open(request)

    def _on_connected(self):
        self.retry.stop()
        self.delay = 1000
        self.status_changed.emit(True)

    def _retry(self, *_):
        if self.closed or self.retry.isActive():
            return
        self.status_changed.emit(False)
        self.retry.start(self.delay)
        self.delay = min(30000, self.delay * 2)

    def _reconnect(self):
        # The HTTP client renews an expired access token before opening the socket.
        run_async(self.auth.api.get, self.connect, self._retry, "/auth/me")

    def _on_message(self, message):
        try:
            data = json.loads(message)
        except ValueError:
            return
        if isinstance(data, dict) and not self.closed:
            self.event_received.emit(data)

    def close(self):
        self.closed = True
        self.retry.stop()
        self.socket.close()
