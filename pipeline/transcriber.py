import queue
import numpy as np
import json
import os
from faster_whisper import WhisperModel
from pipeline.preprocessor import preprocess
from pipeline.diarizer import Diarizer
from pipeline.output import OutputHandler

SAMPLE_RATE = 16000

# Whisper hallucination phrases to ignore
HALLUCINATIONS = {
    "you", "so", ".", "..", "...", "thank you", "thanks",
    "bye", "okay", "ok", "hmm", "uh", "um", "", "the", "and",
    "that's", "that is", "think", "key", "it's", "it is",
    "and so", "and the", "i think", "you know", "like",
    "kind of", "sort of", "you're", "i'm"
}

class Transcriber:
    def __init__(self, audio_queue: queue.Queue, model_size: str = "base", hf_token: str = None, participant_tracker=None):
        print(f"[Transcriber] Loading Whisper model '{model_size}'...")
        self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
        self.audio_queue = audio_queue
        self.diarizer = Diarizer(hf_token) if hf_token else None
        self.participant_tracker = participant_tracker
        print("[Transcriber] Ready.")

    def _friendly_name(self, speaker_id: str) -> str:
        """Get display name for a speaker using participant tracker."""
        if self.participant_tracker:
            return self.participant_tracker.get_speaker_name(speaker_id)
        return speaker_id

    def _is_hallucination(self, text: str) -> bool:
        """Detect Whisper hallucinations (generic filler text)."""
        text_lower = text.strip().lower()
        
        # Check exact matches
        if text_lower in HALLUCINATIONS or len(text_lower) < 3:
            return True
        
        # Check if it's mostly hallucination phrases
        words = text_lower.split()
        if len(words) > 0:
            halluc_words = sum(1 for w in words if w in HALLUCINATIONS)
            if halluc_words / len(words) > 0.7:  # If >70% hallucination words
                return True
        
        return False

    def transcribe_chunk(self, audio: np.ndarray) -> list:
        if self.diarizer:
            try:
                segments = self.diarizer.diarize(audio)
            except Exception as e:
                print(f"[Transcriber] Diarization failed: {e}")
                segments = [{"speaker": "SPEAKER_00", "start": 0, "end": len(audio)/SAMPLE_RATE, "text": ""}]
        else:
            segments = [{"speaker": "SPEAKER_00", "start": 0, "end": len(audio)/SAMPLE_RATE, "text": ""}]

        results = []
        for seg in segments:
            start_sample = int(seg["start"] * SAMPLE_RATE)
            end_sample = int(seg["end"] * SAMPLE_RATE)
            chunk = audio[start_sample:end_sample]

            if len(chunk) < SAMPLE_RATE * 0.5:
                continue

            try:
                whisper_segs, _ = self.model.transcribe(
                    chunk,
                    beam_size=5,
                    language="en",
                    vad_filter=True,           # built-in VAD — skips silence
                    vad_parameters={"min_silence_duration_ms": 300}  # Reduced from 500
                )
                text = " ".join(s.text.strip() for s in whisper_segs).strip()

                if text and not self._is_hallucination(text):
                    seg["text"] = text
                    seg["speaker"] = self._friendly_name(seg["speaker"])
                    results.append(seg)
            except Exception as e:
                print(f"[Transcriber] Error transcribing chunk: {e}")
                continue

        return results

    def start(self, output: OutputHandler):
        print("[Transcriber] Waiting for audio chunks...")
        no_audio_count = 0
        max_no_audio_attempts = 60  # ~2 minutes without audio
        
        while True:
            try:
                raw_audio = self.audio_queue.get(timeout=2)
                no_audio_count = 0  # Reset counter on successful audio
            except queue.Empty:
                no_audio_count += 1
                if no_audio_count >= max_no_audio_attempts:
                    print("[Transcriber] Warning: No audio received for 2 minutes. Check your audio device!")
                    no_audio_count = 0  # Reset and continue waiting
                continue

            processed = preprocess(raw_audio)
            if processed is None:
                continue

            results = self.transcribe_chunk(processed)
            for r in results:
                print(f"[Transcript] {r['speaker']}: {r['text']}")
                output.write(r['speaker'], r['text'])