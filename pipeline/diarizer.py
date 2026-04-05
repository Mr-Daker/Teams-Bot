import numpy as np
from scipy import signal

SAMPLE_RATE = 16000

class Diarizer:
    """
    Speaker diarization using either pyannote (if HF token) or energy-based detection.
    """
    def __init__(self, hf_token: str = None):
        self.hf_token = hf_token
        self.use_pyannote = False
        self.pipeline = None
        
        if hf_token:
            try:
                from pyannote.audio import Pipeline
                self.pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=hf_token
                )
                self.use_pyannote = True
                print("[Diarizer] ✅ Using pyannote speaker diarization")
            except Exception as e:
                print(f"[Diarizer] ⚠️ Pyannote failed ({e}). Falling back to energy-based.")
                self.use_pyannote = False
        
        if not self.use_pyannote:
            print("[Diarizer] Using improved energy-based speaker detection")
            self.window = int(SAMPLE_RATE * 0.5)   # 0.5s windows for faster detection
            self.hop = int(SAMPLE_RATE * 0.1)      # 0.1s hop
            self.speaker_profiles = {}  # Store spectral profiles for each speaker

    def _extract_mfcc(self, audio: np.ndarray) -> np.ndarray:
        """Extract basic spectral features for speaker characterization (no librosa needed)."""
        try:
            # Simple spectral centroid without librosa
            fft = np.abs(np.fft.rfft(audio))
            freq = np.fft.rfftfreq(len(audio), 1/SAMPLE_RATE)
            spectral_centroid = np.sum(freq * fft) / np.sum(fft) if np.sum(fft) > 0 else 0
            
            # Spectral flatness
            geometric_mean = np.exp(np.mean(np.log(fft + 1e-10)))
            arithmetic_mean = np.mean(fft)
            spectral_flatness = geometric_mean / arithmetic_mean if arithmetic_mean > 0 else 0
            
            # Zero crossing rate
            zcr = np.sum(np.abs(np.diff(np.sign(audio)))) / (2 * len(audio))
            
            return np.array([spectral_centroid, spectral_flatness, zcr])
        except:
            return np.array([0, 0, 0])

    def _speaker_distance(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Compute distance between speaker profiles."""
        return np.linalg.norm(features1 - features2)

    def _energy_based_diarize(self, audio: np.ndarray) -> list:
        """Improved energy + spectral based speaker detection."""
        segments = []
        energies = []
        mfccs = []

        # Extract energy and spectral features
        for start in range(0, len(audio) - self.window, self.hop):
            chunk = audio[start:start + self.window]
            energy = float(np.sqrt(np.mean(chunk ** 2)))
            mfcc = self._extract_mfcc(chunk)
            energies.append(energy)
            mfccs.append(mfcc)

        if not energies:
            return [{"speaker": "SPEAKER_00", "start": 0,
                     "end": len(audio) / SAMPLE_RATE, "text": ""}]

        energies = np.array(energies)
        
        # Smooth energy curve to reduce noise sensitivity
        if len(energies) > 5:
            energies = signal.medfilt(energies, kernel_size=5)

        # Detect speaker changes using both energy jumps and spectral changes
        speaker_sequence = [0]  # Start with speaker 0
        current_speaker = 0
        
        # More sensitive thresholds for speaker change detection
        energy_std = np.std(energies)
        energy_threshold = energy_std * 0.5  # More sensitive (was 0.8)
        
        for i in range(1, len(energies)):
            energy_change = abs(energies[i] - energies[i-1])
            spectral_dist = self._speaker_distance(mfccs[i], mfccs[i-1])
            
            # Detect speaker change if:
            # - Energy drops significantly (pause/new speaker)
            # - Spectral characteristics change (different voice)
            energy_drops = (energies[i] < energies[i-1] * 0.3) or (energies[i-1] < energies[i] * 0.3)
            
            if (energy_drops and energy_change > 0.0001) or \
               (spectral_dist > 1.0 and energy_change > 0.0003):
                current_speaker += 1
            
            speaker_sequence.append(current_speaker)

        # Group consecutive windows into segments  
        current_start = 0
        current_sp = speaker_sequence[0]
        
        for i in range(1, len(speaker_sequence)):
            if speaker_sequence[i] != current_sp or i == len(speaker_sequence) - 1:
                segments.append({
                    "speaker": f"SPEAKER_0{current_sp % 4}",
                    "start": round(current_start * self.hop / SAMPLE_RATE, 2),
                    "end": round(i * self.hop / SAMPLE_RATE, 2),
                    "text": ""
                })
                current_start = i
                current_sp = speaker_sequence[i]

        # Add final segment
        segments.append({
            "speaker": f"SPEAKER_0{current_sp % 4}",
            "start": round(current_start * self.hop / SAMPLE_RATE, 2),
            "end": round(len(audio) / SAMPLE_RATE, 2),
            "text": ""
        })

        return segments if segments else [
            {"speaker": "SPEAKER_00", "start": 0,
             "end": len(audio) / SAMPLE_RATE, "text": ""}
        ]

    def diarize(self, audio: np.ndarray) -> list:
        """Perform speaker diarization."""
        if self.use_pyannote and self.pipeline:
            try:
                from pydub import AudioSegment
                import io
                
                # Convert numpy to wav bytes for pyannote
                audio_int16 = np.int16(audio * 32767)
                audio_bytes = audio_int16.tobytes()
                
                # Create temporary file for pyannote
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    import wave
                    with wave.open(f.name, 'wb') as wav_file:
                        wav_file.setnchannels(1)
                        wav_file.setsampwidth(2)
                        wav_file.setframerate(SAMPLE_RATE)
                        wav_file.writeframes(audio_bytes)
                    
                    diarization = self.pipeline(f.name)
                    
                    segments = []
                    speaker_map = {}
                    speaker_id = 0
                    
                    for turn, _, speaker in diarization.itertracks(yield_label=True):
                        if speaker not in speaker_map:
                            speaker_map[speaker] = f"SPEAKER_0{speaker_id % 4}"
                            speaker_id += 1
                        
                        segments.append({
                            "speaker": speaker_map[speaker],
                            "start": round(turn.start, 2),
                            "end": round(turn.end, 2),
                            "text": ""
                        })
                    
                    return segments if segments else self._energy_based_diarize(audio)
            except Exception as e:
                print(f"[Diarizer] Pyannote error: {e}. Falling back to energy-based.")
        
        return self._energy_based_diarize(audio)