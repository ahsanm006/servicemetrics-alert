import os
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["path", "status"])
LATENCY = Histogram(
	"http_request_duration_seconds",
	"Request duration in seconds",
	["path"],
	buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
KNOWN_PATHS = {"/ok", "/fail", "/slow"}

class Handler(BaseHTTPRequestHandler):
	def reply(self, status, body, content_type):
		self.send_response(status)
		self.send_header("Content-Type", content_type)
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_GET(self):
		path = self.path.split("?")[0]
		if path == "/metrics":
			self.reply(200, generate_latest(), CONTENT_TYPE_LATEST)
			return
		start = time.perf_counter()
		if path == "/ok":
			time.sleep(random.uniform(0.01, 0.1))
			status, body = 200, b"ok\n"
		elif path == "/slow":
			time.sleep(random.uniform(0.5, 1.5))
			status, body = 200, b"slow but ok\n"
		elif path == "/fail":
			time.sleep(random.uniform(0.01, 0.1))
			status, body = 500, b"something broke\n"
		else:
			status, body = 404, b"not found\n"

		label = path if path in KNOWN_PATHS else "other"
		LATENCY.labels(label).observe(time.perf_counter() - start)
		REQUESTS.labels(label, str(status)).inc()
		self.reply(status, body, "text/plain")

if __name__ == "__main__":
	host = os.environ.get("APP_HOST", "127.0.0.1")
	port = int(os.environ.get("APP_PORT", "8088"))
	ThreadingHTTPServer((host, port), Handler).serve_forever()
