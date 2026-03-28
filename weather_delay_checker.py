"""
Weather-Aware Order Delay Checker
Checks weather for each order's city and flags potential delivery delays.
Uses OpenWeatherMap API with concurrent fetching.
Uses Groq AI to generate personalized apology messages.
"""

import asyncio
import aiohttp
import ssl
import certifi
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

WEATHER_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
WEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
ORDERS_FILE = "orders.json"

# Weather conditions that cause delays
DELAY_CONDITIONS = {"Rain", "Snow", "Extreme"}


async def generate_apology_with_groq(
    session: aiohttp.ClientSession,
    customer: str,
    city: str,
    weather_condition: str,
    weather_description: str
) -> str:
    """
    Use Groq AI to generate a personalized weather-aware apology message.
    """
    prompt = f"""Generate a short, friendly apology message for a delivery delay.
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

Example: "Hi Alice, your order to New York is delayed due to heavy rain. We appreciate your patience!"
"""

    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 150,
        "temperature": 0.7
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }

    async with session.post(GROQ_URL, json=payload, headers=headers) as response:
        data = await response.json()
        if response.status == 200:
            text = data["choices"][0]["message"]["content"]
            return text.strip().strip('"')
        else:
            error_msg = data.get("error", {}).get("message", "Unknown error")
            raise Exception(f"Groq API error: {error_msg}")


async def fetch_weather(session: aiohttp.ClientSession, city: str) -> dict:
    """
    Fetch current weather for a city from OpenWeatherMap API.
    Returns weather data or error information.
    """
    params = {
        "q": city,
        "appid": WEATHER_API_KEY,
        "units": "metric"
    }

    try:
        async with session.get(WEATHER_BASE_URL, params=params) as response:
            data = await response.json()

            if response.status == 200:
                return {
                    "success": True,
                    "city": city,
                    "weather_main": data["weather"][0]["main"],
                    "description": data["weather"][0]["description"],
                    "temp": data["main"]["temp"]
                }
            else:
                return {
                    "success": False,
                    "city": city,
                    "error": data.get("message", "Unknown error")
                }
    except Exception as e:
        return {
            "success": False,
            "city": city,
            "error": str(e)
        }


async def process_orders(orders: list) -> tuple:
    """
    Process all orders concurrently, fetching weather for each city.
    Updates order status based on weather conditions.
    Uses Groq AI to generate apology messages.
    """
    # Create SSL context with proper certificates
    ssl_context = ssl.create_default_context(cafile=certifi.where())
    connector = aiohttp.TCPConnector(ssl=ssl_context)

    async with aiohttp.ClientSession(connector=connector) as session:
        # Create tasks for concurrent weather fetching
        weather_tasks = [fetch_weather(session, order["city"]) for order in orders]

        # Execute all weather API calls concurrently
        weather_results = await asyncio.gather(*weather_tasks)

        # Process results and collect delayed orders for AI message generation
        messages = []
        delayed_orders_info = []

        for order, weather in zip(orders, weather_results):
            if weather["success"]:
                weather_main = weather["weather_main"]
                print(f"[OK] {order['city']}: {weather_main} ({weather['description']}, {weather['temp']}°C)")

                # Check if weather causes delay
                if weather_main in DELAY_CONDITIONS:
                    order["status"] = "Delayed"
                    delayed_orders_info.append({
                        "order": order,
                        "weather_main": weather_main,
                        "description": weather["description"]
                    })
                    print(f"    Status updated to DELAYED")
            else:
                print(f"[ERROR] {order['city']}: {weather['error']}")

        # Generate AI apology messages concurrently for all delayed orders
        if delayed_orders_info:
            print("\nGenerating AI-powered apology messages with Groq...")

            apology_tasks = [
                generate_apology_with_groq(
                    session,
                    info["order"]["customer"],
                    info["order"]["city"],
                    info["weather_main"],
                    info["description"]
                )
                for info in delayed_orders_info
            ]

            apology_results = await asyncio.gather(*apology_tasks)

            for info, apology in zip(delayed_orders_info, apology_results):
                messages.append({
                    "order_id": info["order"]["order_id"],
                    "message": apology
                })

    return orders, messages


def load_orders() -> list:
    """Load orders from JSON file."""
    with open(ORDERS_FILE, "r") as f:
        return json.load(f)


def save_orders(orders: list) -> None:
    """Save updated orders to JSON file."""
    with open(ORDERS_FILE, "w") as f:
        json.dump(orders, f, indent=2)


async def main():
    """Main entry point."""
    print("=" * 60)
    print("Weather-Aware Order Delay Checker (with Groq AI)")
    print("=" * 60)

    if not WEATHER_API_KEY:
        print("ERROR: OPENWEATHERMAP_API_KEY not found in environment variables.")
        return

    if not GROQ_API_KEY:
        print("ERROR: GROQ_API_KEY not found in environment variables.")
        return

    print(f"\nLoading orders from {ORDERS_FILE}...")
    orders = load_orders()
    print(f"Found {len(orders)} orders to process.\n")

    print("Fetching weather data concurrently...\n")
    updated_orders, apology_messages = await process_orders(orders)

    # Save updated orders
    save_orders(updated_orders)
    print(f"\nOrders saved to {ORDERS_FILE}")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)

    delayed_count = sum(1 for o in updated_orders if o["status"] == "Delayed")
    print(f"Total orders processed: {len(updated_orders)}")
    print(f"Orders delayed due to weather: {delayed_count}")

    if apology_messages:
        print("\nAI-Generated Apology Messages (Groq):")
        for msg in apology_messages:
            print(f"  Order {msg['order_id']}: {msg['message']}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
