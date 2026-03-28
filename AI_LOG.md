# AI Log - Weather-Aware Order Delay Checker

## Prompts Used to Build the Solution

### 1. Parallel Fetching Logic

**Prompt:**
```
Build a script that checks the weather for each order's city and flags potential delivery delays.
Requirements:
1. Parallel Fetching: Loop through the orders.json and fetch the current weather for each city using the OpenWeatherMap API.
   Constraint: You must trigger these API calls concurrently (e.g., Promise.all in JS or asyncio.gather in Python), not one by one.
```

**AI Response - Key Implementation:**
```python
# Create tasks for concurrent weather fetching
weather_tasks = [fetch_weather(session, order["city"]) for order in orders]

# Execute all weather API calls concurrently using asyncio.gather
weather_results = await asyncio.gather(*weather_tasks)
```

The solution uses Python's `asyncio.gather()` to execute all weather API calls in parallel. Each city's weather is fetched simultaneously rather than sequentially, improving performance.

---

### 2. Error Handling Logic

**Prompt:**
```
Error Handling: Your script must handle the InvalidCity123 case. The error for that city should be logged, but the script must not crash—it should finish processing the other valid cities.
```

**AI Response - Key Implementation:**
```python
async def fetch_weather(session: aiohttp.ClientSession, city: str) -> dict:
    try:
        async with session.get(WEATHER_BASE_URL, params=params) as response:
            data = await response.json()
            if response.status == 200:
                return {"success": True, "city": city, ...}
            else:
                return {"success": False, "city": city, "error": data.get("message", "Unknown error")}
    except Exception as e:
        return {"success": False, "city": city, "error": str(e)}
```

The solution wraps API calls in try-except blocks and returns a dictionary with `success: False` for failed requests. The main loop checks this flag and logs errors while continuing to process other orders:

```python
for order, weather in zip(orders, weather_results):
    if weather["success"]:
        # Process successful weather data
    else:
        print(f"[ERROR] {order['city']}: {weather['error']}")
        # Continue processing - script doesn't crash
```

---

### 3. AI-Generated Apology Messages (Groq API)

**Prompt:**
```
Use Groq API to generate personalized apology messages.
API: https://api.groq.com/openai/v1/chat/completions
```

**AI Response - Prompt sent to Groq:**
```
Generate a short, friendly apology message for a delivery delay.
Customer name: {customer}
Delivery city: {city}
Weather condition: {weather_condition} ({weather_description})

Requirements:
- Address the customer by their first name only
- Mention the city and weather condition
- Be empathetic and appreciative of their patience
- Keep it to 1-2 sentences max
- Do not use emojis
- Return ONLY the message, nothing else
```

---

## Summary

| Feature | Implementation |
|---------|----------------|
| Parallel Fetching | `asyncio.gather()` with aiohttp |
| Error Handling | Try-except with success/failure dict |
| AI Messages | Groq API (llama-3.1-8b-instant) |
| Security | API keys in .env file |
