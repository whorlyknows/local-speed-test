import requests
import time
import threading


class SpeedTestBackend:
    """Lightweight speed test engine using Cloudflare's global CDN endpoints."""

    def __init__(self):
        self.servers = []
        self.best_server = None
        self.download_speed = 0.0   # bytes per second
        self.upload_speed = 0.0     # bytes per second
        self.ping = 0.0             # milliseconds
        self.cancel_test = False
        self.ping_stats = None
        self._session = None

    def _get_session(self):
        """Reuse a single requests.Session for connection pooling."""
        if self._session is None:
            self._session = requests.Session()
            self._session.headers.update({
                "User-Agent": "SpeedTestApp/1.0"
            })
        return self._session

    def get_config(self):
        """No remote config needed for Cloudflare approach."""
        return True

    def get_servers(self):
        """Populate the server list with Cloudflare CDN."""
        self.servers = [
            {
                "name": "Global CDN",
                "sponsor": "Cloudflare",
                "url": "https://speed.cloudflare.com",
            }
        ]
        return True

    def test_latency(self):
        """Measure round-trip latency to the Cloudflare edge."""
        if not self.servers:
            return False

        self.best_server = self.servers[0]
        url = "https://speed.cloudflare.com/__down?bytes=0"
        session = self._get_session()
        pings = []

        for _ in range(5):
            try:
                start = time.perf_counter()
                r = session.get(url, timeout=3)
                if r.status_code == 200:
                    pings.append((time.perf_counter() - start) * 1000)
            except Exception:
                pass

        if not pings:
            return False

        # Use median ping for stability (less affected by outliers than min)
        pings.sort()
        self.ping = pings[len(pings) // 2]
        return True

    def test_ping(self, count=20, progress_callback=None):
        """Run a dedicated ping test with detailed statistics.

        Stores results in self.ping_stats = {min, avg, max, jitter, samples}.
        Calls progress_callback(ping_stats_so_far) after each sample.
        """
        url = "https://speed.cloudflare.com/__down?bytes=0"
        session = self._get_session()
        pings = []

        for i in range(count):
            if self.cancel_test:
                break
            try:
                start = time.perf_counter()
                r = session.get(url, timeout=3)
                if r.status_code == 200:
                    ms = (time.perf_counter() - start) * 1000
                    pings.append(ms)
            except Exception:
                pass

            if pings:
                avg = sum(pings) / len(pings)
                # Jitter = average of absolute differences between consecutive pings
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

            time.sleep(0.15)  # small gap between pings

        if not pings:
            self.ping_stats = None
            return False

        self.ping = self.ping_stats["avg"]
        return True

    def test_download(self, progress_callback=None):
        """Multi-threaded download speed test (~10 seconds)."""
        self.cancel_test = False
        self.download_speed = 0.0
        session = self._get_session()
        url = "https://speed.cloudflare.com/__down?bytes=25000000"  # 25 MB
        num_threads = 4
        total_bytes = [0] * num_threads
        start_time = time.perf_counter()
        duration = 10  # seconds

        def download_worker(idx):
            while not self.cancel_test:
                elapsed = time.perf_counter() - start_time
                if elapsed >= duration:
                    break
                try:
                    # Set a generous timeout so slow connections aren't cut short
                    with session.get(url, stream=True, timeout=30) as r:
                        for chunk in r.iter_content(chunk_size=65536):
                            if self.cancel_test or time.perf_counter() - start_time >= duration:
                                break
                            if chunk:
                                total_bytes[idx] += len(chunk)
                except Exception:
                    # Brief pause on error to avoid tight retry loops
                    time.sleep(0.2)

        threads = []
        for i in range(num_threads):
            t = threading.Thread(target=download_worker, args=(i,), daemon=True)
            t.start()
            threads.append(t)

        # Poll progress at ~10 Hz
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

        # Final calculation
        elapsed = time.perf_counter() - start_time
        if elapsed > 0:
            self.download_speed = sum(total_bytes) / elapsed

    def test_upload(self, progress_callback=None):
        """Multi-threaded upload speed test (~10 seconds)."""
        self.cancel_test = False
        self.upload_speed = 0.0
        session = self._get_session()
        url = "https://speed.cloudflare.com/__up"
        num_threads = 4
        total_bytes = [0] * num_threads
        start_time = time.perf_counter()
        duration = 10  # seconds

        # Pre-allocate a 2 MB payload (smaller than download to reduce memory)
        payload = b'\x00' * (2 * 1024 * 1024)

        def upload_worker(idx):
            while not self.cancel_test:
                elapsed = time.perf_counter() - start_time
                if elapsed >= duration:
                    break
                try:
                    r = session.post(url, data=payload, timeout=30)
                    if r.status_code == 200:
                        total_bytes[idx] += len(payload)
                except Exception:
                    time.sleep(0.2)

        threads = []
        for i in range(num_threads):
            t = threading.Thread(target=upload_worker, args=(i,), daemon=True)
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
