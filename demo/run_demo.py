import requests

print("<- Start limited->")
for i in range(10):
    res = requests.get(
        "http://127.0.0.1:8000/limited",
        timeout=5,
    )

    print(
        f"Request {i + 1}: "
        f"HTTP {res.status_code} | "
        f"{res.json()} | "
        f"Retry-After: {res.headers.get('Retry-After', '0')}"
    )
print("<- End limited ->")
print("-----------------")
print("<- Start unlimited ")
for i in range(10):
    res = requests.get(
        "http://127.0.0.1:8000/unlimited",
        timeout=5,
    )

    print(
        f"Request {i + 1}: "
        f"HTTP {res.status_code} | "
        f"{res.json()} | "
        f"Retry-After: {res.headers.get('Retry-After', '0')}"
    )
print("<- End unlimited ->")