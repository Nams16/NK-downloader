from app.core.rate_limit import SlidingWindowRateLimiter


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_allows_up_to_limit_then_blocks_and_recovers():
    clock = Clock()
    limiter = SlidingWindowRateLimiter(2, 10, clock=clock)
    assert limiter.hit("a") == (True, 0.0)
    assert limiter.hit("a") == (True, 0.0)
    allowed, retry = limiter.hit("a")
    assert not allowed and retry == 10
    # other keys are independent
    assert limiter.hit("b")[0]
    clock.now = 10.5
    assert limiter.hit("a")[0]


def test_memory_is_bounded():
    clock = Clock()
    limiter = SlidingWindowRateLimiter(1, 10, clock=clock, max_keys=10)
    for i in range(100):
        clock.now += 0.01
        limiter.hit(str(i))
    assert len(limiter._hits) <= 10
