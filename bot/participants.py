import json
import os

class ParticipantTracker:
    """Track and save participant names from Teams meeting."""
    
    def __init__(self):
        self.config_path = os.path.join(os.path.dirname(__file__), "..", "speaker_names.json")
        self.participants = self._load_config()
        self.speaker_id = 0
    
    def _load_config(self):
        """Load existing speaker names from config."""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    return json.load(f)
        except:
            pass
        
        # Return defaults if not found
        return {
            "SPEAKER_00": "Participant 1",
            "SPEAKER_01": "Participant 2",
            "SPEAKER_02": "Participant 3",
            "SPEAKER_03": "Participant 4",
        }
    
    def add_participant(self, name: str):
        """Add a new participant and update config."""
        speaker_id = f"SPEAKER_0{self.speaker_id % 4}"
        
        # Don't override if already set to a real participant name
        if self.participants.get(speaker_id, "").startswith("Participant"):
            self.participants[speaker_id] = name
            self.speaker_id += 1
            self._save_config()
            return True
        return False
    
    def _save_config(self):
        """Save participant names to speaker_names.json."""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, 'w') as f:
                json.dump(self.participants, f, indent=2)
            print(f"[Participants] Updated speaker names: {self.participants}")
        except Exception as e:
            print(f"[Participants] Error saving config: {e}")
    
    def get_speaker_name(self, speaker_id: str) -> str:
        """Get the name for a speaker ID."""
        return self.participants.get(speaker_id, f"Speaker {speaker_id}")
