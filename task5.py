from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
import time
import unittest
from unittest.mock import MagicMock, patch




@dataclass(frozen=True)
class HttpRequest:
    url: str
    method: str = "GET"
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[str] = None
    timeout: int = 30
    retries: int = 3
    auth_token: Optional[str] = None
    proxy: Optional[str] = None
    ssl_verify: bool = True
    follow_redirects: bool = True
    cache_ttl: int = 0
    compression: Optional[str] = None


@dataclass
class HttpResponse:
    status_code: int
    body: str
    headers: Dict[str, str] = field(default_factory=dict)




class HttpRequestBuilder:


    def __init__(self, url: str):
        self._url = url
        self._method = "GET"
        self._headers: Dict[str, str] = {}
        self._body: Optional[str] = None
        self._timeout: int = 30
        self._retries: int = 3
        self._auth_token: Optional[str] = None
        self._proxy: Optional[str] = None
        self._ssl_verify: bool = True
        self._follow_redirects: bool = True
        self._cache_ttl: int = 0
        self._compression: Optional[str] = None

    def method(self, method: str) -> HttpRequestBuilder:
        self._method = method.upper()
        return self

    def header(self, key: str, value: str) -> HttpRequestBuilder:
        self._headers[key] = value
        return self

    def body(self, body: str) -> HttpRequestBuilder:
        self._body = body
        return self

    def timeout(self, seconds: int) -> HttpRequestBuilder:
        self._timeout = seconds
        return self

    def retries(self, count: int) -> HttpRequestBuilder:
        self._retries = count
        return self

    def auth_token(self, token: str) -> HttpRequestBuilder:
        self._auth_token = token
        return self

    def proxy(self, proxy_url: str) -> HttpRequestBuilder:
        self._proxy = proxy_url
        return self

    def ssl_verify(self, verify: bool) -> HttpRequestBuilder:
        self._ssl_verify = verify
        return self

    def follow_redirects(self, follow: bool) -> HttpRequestBuilder:
        self._follow_redirects = follow
        return self

    def cache(self, ttl_seconds: int) -> HttpRequestBuilder:
        self._cache_ttl = ttl_seconds
        return self

    def compression(self, algo: str) -> HttpRequestBuilder:
        self._compression = algo
        return self

    def build(self) -> HttpRequest:
        if not self._url:
            raise ValueError("URL is required")
        if self._method not in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD"}:
            raise ValueError(f"Unknown HTTP method: {self._method}")
        if self._method in {"GET", "HEAD"} and self._body:
            raise ValueError(f"Method {self._method} should not have a body")
        if self._timeout <= 0:
            raise ValueError("Timeout must be positive")
        if self._retries < 0:
            raise ValueError("Retries must be >= 0")
        if self._cache_ttl < 0:
            raise ValueError("Cache TTL must be >= 0")

        return HttpRequest(
            url=self._url,
            method=self._method,
            headers=dict(self._headers),
            body=self._body,
            timeout=self._timeout,
            retries=self._retries,
            auth_token=self._auth_token,
            proxy=self._proxy,
            ssl_verify=self._ssl_verify,
            follow_redirects=self._follow_redirects,
            cache_ttl=self._cache_ttl,
            compression=self._compression,
        )




class Middleware(ABC):

    @abstractmethod
    def handle(self, request: HttpRequest) -> HttpResponse: ...




class NullMiddleware(Middleware):


    def handle(self, request: HttpRequest) -> HttpResponse:
        return HttpResponse(status_code=200, body="OK")




class MiddlewareDecorator(Middleware, ABC):

    def __init__(self, wrapped: Middleware):
        self._wrapped = wrapped

    def handle(self, request: HttpRequest) -> HttpResponse:
        request = self._before(request)
        response = self._wrapped.handle(request)
        return self._after(response)

    def _before(self, request: HttpRequest) -> HttpRequest:
        return request

    def _after(self, response: HttpResponse) -> HttpResponse:
        return response


class LoggingMiddleware(MiddlewareDecorator):

    def __init__(self, wrapped: Middleware, logger=None):
        super().__init__(wrapped)
        self._logger = logger or print

    def _before(self, request: HttpRequest) -> HttpRequest:
        self._logger(f"[LOG] {request.method} {request.url}")
        return request

    def _after(self, response: HttpResponse) -> HttpResponse:
        self._logger(f"[LOG] Response: {response.status_code}")
        return response


class AuthMiddleware(MiddlewareDecorator):
    """Устраняет: if middleware_flags & 0x02"""

    def _before(self, request: HttpRequest) -> HttpRequest:
        if request.auth_token:
            new_headers = {**request.headers, "Authorization": f"Bearer {request.auth_token}"}
            return HttpRequest(
                url=request.url, method=request.method,
                headers=new_headers, body=request.body,
                timeout=request.timeout, retries=request.retries,
                auth_token=request.auth_token, proxy=request.proxy,
                ssl_verify=request.ssl_verify, follow_redirects=request.follow_redirects,
                cache_ttl=request.cache_ttl, compression=request.compression,
            )
        return request


class CacheMiddleware(MiddlewareDecorator):

    def __init__(self, wrapped: Middleware):
        super().__init__(wrapped)
        self._cache: Dict[str, HttpResponse] = {}

    def handle(self, request: HttpRequest) -> HttpResponse:
        if request.cache_ttl > 0 and request.url in self._cache:
            return self._cache[request.url]
        response = self._wrapped.handle(request)
        if request.cache_ttl > 0:
            self._cache[request.url] = response
        return response


class RetryMiddleware(MiddlewareDecorator):

    def handle(self, request: HttpRequest) -> HttpResponse:
        last_exc = None
        for attempt in range(request.retries + 1):
            try:
                return self._wrapped.handle(request)
            except Exception as e:
                last_exc = e
        raise RuntimeError(f"All {request.retries} retries failed") from last_exc


class CompressionMiddleware(MiddlewareDecorator):

    def _before(self, request: HttpRequest) -> HttpRequest:
        if request.compression:
            new_headers = {**request.headers, "Accept-Encoding": request.compression}
            return HttpRequest(
                url=request.url, method=request.method,
                headers=new_headers, body=request.body,
                timeout=request.timeout, retries=request.retries,
                auth_token=request.auth_token, proxy=request.proxy,
                ssl_verify=request.ssl_verify, follow_redirects=request.follow_redirects,
                cache_ttl=request.cache_ttl, compression=request.compression,
            )
        return request




class MiddlewareChainBuilder:

    def __init__(self):
        self._chain: Middleware = NullMiddleware()

    def with_logging(self, logger=None) -> MiddlewareChainBuilder:
        self._chain = LoggingMiddleware(self._chain, logger)
        return self

    def with_auth(self) -> MiddlewareChainBuilder:
        self._chain = AuthMiddleware(self._chain)
        return self

    def with_cache(self) -> MiddlewareChainBuilder:
        self._chain = CacheMiddleware(self._chain)
        return self

    def with_retry(self) -> MiddlewareChainBuilder:
        self._chain = RetryMiddleware(self._chain)
        return self

    def with_compression(self) -> MiddlewareChainBuilder:
        self._chain = CompressionMiddleware(self._chain)
        return self

    def build(self) -> Middleware:
        return self._chain




def benchmark(iterations: int = 10_000) -> dict:

    def send_http(_req):
        return {"status": 200, "body": "OK"}

    def execute_with_flags(req, flags):
        result = send_http(req)
        if flags & 0x01: result = result  # log_middleware (заглушка)
        if flags & 0x02: result = result  # auth_middleware
        if flags & 0x04: result = result  # cache_middleware
        if flags & 0x08: result = result  # retry_middleware
        if flags & 0x10: result = result  # compress_middleware
        return result

    chain = (
        MiddlewareChainBuilder()
        .with_logging(logger=lambda _: None)  # suppress output
        .with_auth()
        .with_cache()
        .with_compression()
        .build()
    )
    request = (
        HttpRequestBuilder("https://api.example.com/data")
        .method("GET")
        .build()
    )

    start = time.perf_counter()
    for _ in range(iterations):
        execute_with_flags({}, 0x1F)
    flags_time = time.perf_counter() - start

    start = time.perf_counter()
    for _ in range(iterations):
        chain.handle(request)
    decorator_time = time.perf_counter() - start

    return {
        "iterations": iterations,
        "flags_ms": flags_time * 1000,
        "decorator_ms": decorator_time * 1000,
        "overhead_factor": decorator_time / flags_time,
    }




class TestHttpRequestBuilder(unittest.TestCase):
    def test_minimal_build(self):
        req = HttpRequestBuilder("https://example.com").build()
        self.assertEqual(req.url, "https://example.com")
        self.assertEqual(req.method, "GET")

    def test_fluent_interface(self):
        req = (
            HttpRequestBuilder("https://api.example.com")
            .method("POST")
            .header("Content-Type", "application/json")
            .body('{"key": "value"}')
            .timeout(60)
            .retries(5)
            .auth_token("secret")
            .build()
        )
        self.assertEqual(req.method, "POST")
        self.assertEqual(req.timeout, 60)
        self.assertEqual(req.auth_token, "secret")

    def test_validation_empty_url(self):
        with self.assertRaises(ValueError):
            HttpRequestBuilder("").build()

    def test_validation_invalid_method(self):
        with self.assertRaises(ValueError):
            HttpRequestBuilder("https://x.com").method("INVALID").build()

    def test_validation_get_with_body(self):
        with self.assertRaises(ValueError):
            HttpRequestBuilder("https://x.com").body("data").build()

    def test_validation_negative_timeout(self):
        with self.assertRaises(ValueError):
            HttpRequestBuilder("https://x.com").timeout(-1).build()

    def test_immutability(self):
        req = HttpRequestBuilder("https://x.com").build()
        with self.assertRaises(Exception):
            req.url = "changed"


class TestNullMiddleware(unittest.TestCase):
    def test_returns_response_without_none_checks(self):
        null = NullMiddleware()
        req = HttpRequestBuilder("https://x.com").build()
        resp = null.handle(req)
        self.assertEqual(resp.status_code, 200)


class TestLoggingMiddleware(unittest.TestCase):
    def test_logs_request_and_response(self):
        logs = []
        chain = LoggingMiddleware(NullMiddleware(), logger=logs.append)
        req = HttpRequestBuilder("https://x.com").build()
        chain.handle(req)
        self.assertEqual(len(logs), 2)
        self.assertIn("GET", logs[0])


class TestAuthMiddleware(unittest.TestCase):
    def test_adds_auth_header_when_token_present(self):
        logged_requests = []

        class CapturingMiddleware(Middleware):
            def handle(self, request: HttpRequest) -> HttpResponse:
                logged_requests.append(request)
                return HttpResponse(200, "OK")

        chain = AuthMiddleware(CapturingMiddleware())
        req = HttpRequestBuilder("https://x.com").auth_token("mytoken").build()
        chain.handle(req)
        self.assertIn("Authorization", logged_requests[0].headers)
        self.assertIn("mytoken", logged_requests[0].headers["Authorization"])

    def test_no_header_without_token(self):
        logged_requests = []

        class CapturingMiddleware(Middleware):
            def handle(self, request: HttpRequest) -> HttpResponse:
                logged_requests.append(request)
                return HttpResponse(200, "OK")

        chain = AuthMiddleware(CapturingMiddleware())
        req = HttpRequestBuilder("https://x.com").build()
        chain.handle(req)
        self.assertNotIn("Authorization", logged_requests[0].headers)


class TestCacheMiddleware(unittest.TestCase):
    def test_caches_response(self):
        call_count = [0]

        class CountingMiddleware(Middleware):
            def handle(self, request: HttpRequest) -> HttpResponse:
                call_count[0] += 1
                return HttpResponse(200, "data")

        chain = CacheMiddleware(CountingMiddleware())
        req = HttpRequestBuilder("https://x.com").cache(60).build()
        chain.handle(req)
        chain.handle(req)
        self.assertEqual(call_count[0], 1)


class TestDynamicComposition(unittest.TestCase):
    def test_middleware_order_can_be_changed(self):

        chain1 = (
            MiddlewareChainBuilder()
            .with_logging(logger=lambda _: None)
            .with_auth()
            .build()
        )
        chain2 = (
            MiddlewareChainBuilder()
            .with_auth()
            .with_logging(logger=lambda _: None)
            .build()
        )
        req = HttpRequestBuilder("https://x.com").auth_token("tok").build()
        resp1 = chain1.handle(req)
        resp2 = chain2.handle(req)
        self.assertEqual(resp1.status_code, resp2.status_code)


class TestBenchmark(unittest.TestCase):
    def test_benchmark_runs(self):
        results = benchmark(iterations=1000)
        self.assertGreater(results["flags_ms"], 0)
        self.assertGreater(results["decorator_ms"], 0)
        self.assertLess(results["overhead_factor"], 1000)


if __name__ == "__main__":
    print("\n=== Benchmark ===")
    results = benchmark()
    print(f"Flags approach:     {results['flags_ms']:.2f} ms / {results['iterations']} iterations")
    print(f"Decorator approach: {results['decorator_ms']:.2f} ms / {results['iterations']} iterations")
    print(f"Overhead factor:    {results['overhead_factor']:.1f}x")
    print("Trade-off: декораторы медленнее, но разница незначима на фоне сетевых задержек.")

    print("\n=== Unit Tests ===")
    unittest.main(verbosity=2, exit=False)
