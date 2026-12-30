from fastapi import FastAPI, HTTPException, Depends, Request
from lightweight_ratelimiter import RateLimiter

app = FastAPI(title="demo app for the rate limiter")

limiter = RateLimiter(3,10) # 3 requests within 10 seconds timeframe

# global counter to verify request
limited_count = 0
unlimited_count = 0

def rate_limit(request: Request):
    if request.client is None:
        raise HTTPException(status_code=503, detail="client unavailable")

    user_host = request.client.host
    decision = limiter.check(user_host)

    if not decision.allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={"Retry-After": str(decision.retry_after)},
        )

@app.get("/limited", dependencies=[Depends(rate_limit)])
async def limited():
    global limited_count
    limited_count+=1

    print(f"Limited endpoint executed: {limited_count}")

    return {
        "message": "Request successful",
        "count": limited_count,
    }

@app.get("/unlimited")
async def unlimited():
    global unlimited_count
    unlimited_count += 1

    print(f"Unlimited endpoint executed: {unlimited_count}")

    return {
        "message": "Request successful",
        "count": unlimited_count,
    }