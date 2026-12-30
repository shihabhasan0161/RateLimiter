# lightweight-ratelimiter

A very lightweight sliding window log rate limiter for Python APIs.

## Disclaimer
Developed it for my personal projects. Not intended for production use. Use at your own risk.

## Description

A lightweight, thread-safe Python rate limiter built using the **Sliding Window Log algorithm**, leveraging `deque` for request tracking and `OrderedDict` for efficient user eviction. Features configurable rate limits, bounded memory usage, automatic expiration, and FastAPI integration.

### Complexity
- **Time Complexity:** O(1) amortized per request.
- **Space Complexity:** O(U × L), where U is the maximum number of tracked users and L is the request limit per user.

### Advantages
- Precise rate limiting without fixed-window boundary bursts.
- Accurate retry-time calculations.
- Thread-safe operations with bounded memory usage.

### Limitations
- Higher memory consumption for large request quotas.
- In-memory storage limits scalability across multiple processes and servers.
- Request history is lost upon application restart.

### Future Plans
- [ ] Token Bucket
- [ ] Leaky Bucket
- [ ] Fixed Window Counter
- [ ] Sliding Window Counter
- [ ] Redis support for distributed rate limiting

## Getting Started

### Dependencies

* python >=3.13

### Local Installation

* Clone the repo
```
git clone https://github.com/shihabhasan0161/ratelimiter.git
```
* Go to the project directory
```
cd ratelimiter
```
* Create a virtual environment
```
python -m venv venv
```
* Activate the virtual environment
(for windows)
```
venv\Scripts\activate
```
(for linux/mac)
```
source venv/bin/activate
```

### Executing program

* Install the required packages
```
python -m pip install -e ".[test,demo]"
```
* Run unit tests
```
pytest
```
* Run demo API
```
fastapi dev demo/demo.py
```
* Run demo API script for testing
```
python demo/run_demo.py
```

## Version History
* 0.1.0
    * Initial Release

## License

See [LICENSE.md](LICENSE.md).