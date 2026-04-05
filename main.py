import warnings
warnings.filterwarnings("ignore")

import asyncio
import threading
import queue
import sys

import config
from bot.join import join_teams_meeting
from bot.participants import ParticipantTracker
from pipeline.audio_capture import AudioCapture
from pipeline.transcriber import Transcriber
from pipeline.output import OutputHandler

# Global participant tracker
participant_tracker = ParticipantTracker()

async def main():
    audio_queue = queue.Queue()
    
    # Start audio pipeline BEFORE joining meeting
    output = OutputHandler(filepath=config.OUTPUT_FILE, webhook_url=config.WEBHOOK_URL)
    capture = AudioCapture(audio_queue, config.AUDIO_DEVICE, config.CHUNK_SECONDS)
    transcriber = Transcriber(audio_queue, config.WHISPER_MODEL, getattr(config, 'HF_TOKEN', None), participant_tracker)

    capture_thread = threading.Thread(target=capture.start, daemon=True)
    transcribe_thread = threading.Thread(target=transcriber.start, args=(output,), daemon=True)

    capture_thread.start()
    transcribe_thread.start()
    
    # NOW join Teams meeting (keeps running until Ctrl+C)
    # Pass participant_tracker so it can detect meeting participants
    await join_teams_meeting(config.MEETING_URL, config.BOT_NAME, participant_tracker)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[Main] Stopped. Transcript saved to transcript.txt")
        sys.exit(0)