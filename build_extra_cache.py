import asyncio
import edge_tts

EXTRA_SAMPLES = {
    "briefing": {
        "voice": "en-IN-NeerjaNeural",
        "text": "Good day. All LINGUAVA local AI systems and offline voice heritage nodes are active and ready. How can I help you?",
    },
    "qt_farm": {
        "voice": "en-IN-NeerjaNeural",
        "text": "For farming and fertilizer subsidies, keep your ID card, land ownership record, and bank passbook ready. You can apply at your nearest agriculture or e-service center.",
    },
    "qt_health": {
        "voice": "en-IN-NeerjaNeural",
        "text": "For Ayushman Bharat health card registration, bring your ID card and ration card. You can enroll for free at any nearby Common Service Center or government hospital kiosk.",
    },
    "qt_pension": {
        "voice": "en-IN-NeerjaNeural",
        "text": "For senior citizen monthly pension schemes, submit your age proof, ID card, and bank account details at your local taluk office or e-service center.",
    },
}

async def main():
    for name, data in EXTRA_SAMPLES.items():
        out = f"cache/{name}.mp3"
        comm = edge_tts.Communicate(data["text"], data["voice"], rate="-5%")
        await comm.save(out)
        print(f"Saved {out}")

asyncio.run(main())
