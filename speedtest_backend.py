import threading
import time
import urllib.request
import urllib.error


class _SimpleHttpResponse:
    def __init__(self, response):
        self._response = response
        self.status_code = response.getcode()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def close(self):
        if self._response is not None:
            self._response.close()
            self._response = None

    def read(self):
        if self._response is None:
            return b""
        return self._response.read()

    def iter_content(self, chunk_size=65536):
        if self._response is None:
            return
        while True:
            chunk = self._response.read(chunk_size)
            if not chunk:
                break
            yield chunk


class _SimpleHttpSession:
    def __init__(self):
        self.headers = {"User-Agent": "SpeedTestApp/1.0"}

    def get(self, url, timeout=30, stream=False):
        request = urllib.request.Request(url, headers=self.headers)
        response = urllib.request.urlopen(request, timeout=timeout)
        return _SimpleHttpResponse(response)

    def post(self, url, data=None, timeout=30):
        request_data = data if data is not None else b""
        request = urllib.request.Request(url, data=request_data, headers=self.headers, method="POST")
        response = urllib.request.urlopen(request, timeout=timeout)
        return _SimpleHttpResponse(response)


class SpeedTestBackend:
    def __init__(self):
        self.servers = []
        self.best_server = None
        self.download_speed = 0.0
        self.upload_speed = 0.0
        self.ping = 0.0
        self.cancel_test = False
        self.ping_stats = None
        self._session = None

    def _get_session(self):
        if self._session is None:
            self._session = _SimpleHttpSession()
        return self._session

    def get_config(self):
        return True

    def get_servers(self):
        self.servers = [
            {
                "name": "Global CDN",
                "sponsor": "Cloudflare",
                "url": "https://speed.cloudflare.com",
            }
        ]
        return True

    def test_latency(self):
        if not self.servers:
            return False

        self.best_server = self.servers[0]
        url = "https://speed.cloudflare.com/__down?bytes=0"
        session = self._get_session()
        pings = []

        for _ in range(5):
            try:
                start = time.perf_counter()
                response = session.get(url, timeout=3)
                if response.status_code == 200:
                    pings.append((time.perf_counter() - start) * 1000)
                response.close()
            except Exception:
                pass

        if not pings:
            return False

        pings.sort()
        self.ping = pings[len(pings) // 2]
        return True

    def test_ping(self, count=20, progress_callback=None):
        url = "https://speed.cloudflare.com/__down?bytes=0"
        session = self._get_session()
        pings = []

        for _ in range(count):
            if self.cancel_test:
                break
            try:
                start = time.perf_counter()
                response = session.get(url, timeout=3)
                if response.status_code == 200:
                    ms = (time.perf_counter() - start) * 1000
                    pings.append(ms)
                response.close()
            except Exception:
                pass

            if pings:
                avg = sum(pings) / len(pings)
                jitter = 0.0
                if len(pings) > 1:
                    diffs = [abs(pings[j] - pings[j - 1]) for j in range(1, len(pings))]
                    jitter = sum(diffs) / len(diffs)
                self.ping_stats = {
                    "min": min(pings),
                    "avg": avg,
                    "max": max(pings),
                    "jitter": jitter,
                    "samples": len(pings),
                    "total": count,
                }
                if progress_callback:
                    progress_callback(self.ping_stats)

            time.sleep(0.15)

        if not pings:
            self.ping_stats = None
            return False

        self.ping = self.ping_stats["avg"]
        return True

    def test_download(self, progress_callback=None):
        self.cancel_test = False
        self.download_speed = 0.0
        session = self._get_session()
        url = "https://speed.cloudflare.com/__down?bytes=25000000"
        num_threads = 4
        total_bytes = [0] * num_threads
        start_time = time.perf_counter()
        duration = 10

        def download_worker(idx):
            while not self.cancel_test:
                elapsed = time.perf_counter() - start_time
                if elapsed >= duration:
                    break
                try:
                    with session.get(url, timeout=30) as response:
                        for chunk in response.iter_content(chunk_size=65536):
                            if self.cancel_test or time.perf_counter() - start_time >= duration:
                                break
                            if chunk:
                                total_bytes[idx] += len(chunk)
                except Exception:
                    time.sleep(0.2)

        threads = []
        for _ in range(num_threads):
            t = threading.Thread(target=download_worker, args=(0,), daemon=True)
            t.start()
            threads.append(t)

        while not self.cancel_test:
            elapsed = time.perf_counter() - start_time
            if elapsed > 0:
                self.download_speed = sum(total_bytes) / elapsed
            if progress_callback:
                progress_callback(self.download_speed)
            if elapsed >= duration:
                break
            time.sleep(0.1)

        self.cancel_test = True
        for t in threads:
            t.join(timeout=5)

        elapsed = time.perf_counter() - start_time
        if elapsed > 0:
            self.download_speed = sum(total_bytes) / elapsed

    def test_upload(self, progress_callback=None):
        self.cancel_test = False
        self.upload_speed = 0.0
        session = self._get_session()
        url = "https://speed.cloudflare.com/__up"
        num_threads = 4
        total_bytes = [0] * num_threads
        start_time = time.perf_counter()
        duration = 10
        payload = b'\x00' * (2 * 1024 * 1024)

        def upload_worker(idx):
            while not self.cancel_test:
                elapsed = time.perf_counter() - start_time
                if elapsed >= duration:
                    break
                try:
                    response = session.post(url, data=payload, timeout=30)
                    if response.status_code == 200:
                        total_bytes[idx] += len(payload)
                    response.close()
                except Exception:
                    time.sleep(0.2)

        threads = []
        for _ in range(num_threads):
            t = threading.Thread(target=upload_worker, args=(0,), daemon=True)
            t.start()
            threads.append(t)

        while not self.cancel_test:
            elapsed = time.perf_counter() - start_time
            if elapsed > 0:
                self.upload_speed = sum(total_bytes) / elapsed
            if progress_callback:
                progress_callback(self.upload_speed)
            if elapsed >= duration:
                break
            time.sleep(0.1)

        self.cancel_test = True
        for t in threads:
            t.join(timeout=5)

        elapsed = time.perf_counter() - start_time
        if elapsed > 0:
            self.upload_speed = sum(total_bytes) / elapsed
