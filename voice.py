"""
utils/voice.py
Speech-to-Text and Text-to-Speech helpers.
Falls back gracefully when audio hardware is unavailable.
"""

import io
import os
import logging
import tempfile
import threading
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# ── Optional import guards ────────────────────────────────────────────────────
try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False
    logger.warning("SpeechRecognition not installed — STT disabled.")

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False
    logger.warning("gTTS not installed — online TTS disabled.")

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False
    logger.warning("pyttsx3 not installed — offline TTS disabled.")


# ─────────────────────────────────────────────────────────────────────────────
# SPEECH-TO-TEXT
# ─────────────────────────────────────────────────────────────────────────────

class SpeechToText:
    """Wraps SpeechRecognition library for microphone or audio-file input."""

    def __init__(self, language: str = "en-IN"):
        self.language = language
        self._recognizer = sr.Recognizer() if SR_AVAILABLE else None

    def from_microphone(self, timeout: int = 5, phrase_time_limit: int = 10) -> Tuple[bool, str]:
        """
        Record from the default microphone and return (success, text).

        Returns:
            (True, recognised_text)  on success
            (False, error_message)   on failure
        """
        if not SR_AVAILABLE:
            return False, "SpeechRecognition library not installed."
        try:
            with sr.Microphone() as source:
                logger.info("Adjusting for ambient noise…")
                self._recognizer.adjust_for_ambient_noise(source, duration=0.5)
                logger.info("Listening…")
                audio = self._recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )
            text = self._recognizer.recognize_google(audio, language=self.language)
            logger.info("STT result: %s", text)
            return True, text
        except sr.WaitTimeoutError:
            return False, "No speech detected. Please try again."
        except sr.UnknownValueError:
            return False, "Could not understand audio. Please speak clearly."
        except sr.RequestError as exc:
            return False, f"Speech service error: {exc}"
        except OSError:
            return False, "No microphone found. Use text input instead."

    def from_audio_bytes(self, audio_bytes: bytes, mime: str = "audio/wav") -> Tuple[bool, str]:
        """
        Transcribe raw audio bytes (WAV/WebM etc.) — used by the browser recorder.
        """
        if not SR_AVAILABLE:
            return False, "SpeechRecognition library not installed."
        try:
            audio_file = io.BytesIO(audio_bytes)
            with sr.AudioFile(audio_file) as source:
                audio = self._recognizer.record(source)
            text = self._recognizer.recognize_google(audio, language=self.language)
            return True, text
        except Exception as exc:
            logger.error("STT from bytes error: %s", exc)
            return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# TEXT-TO-SPEECH
# ─────────────────────────────────────────────────────────────────────────────

class TextToSpeech:
    """
    Dual TTS engine:
      1. gTTS (online, high quality) → returns mp3 bytes for browser playback
      2. pyttsx3 (offline, plays system speaker directly)
    """

    def __init__(self, language: str = "en", slow: bool = False):
        self.language = language
        self.slow     = slow
        self._pyttsx3_engine = None
        self._engine_lock    = threading.Lock()

    # ── gTTS ─────────────────────────────────────────────────────────────────
    def to_mp3_bytes(self, text: str) -> Optional[bytes]:
        """Convert text to MP3 bytes using gTTS (requires internet)."""
        if not GTTS_AVAILABLE:
            return None
        try:
            tts = gTTS(text=text, lang=self._gtts_lang(), slow=self.slow)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            buf.seek(0)
            return buf.read()
        except Exception as exc:
            logger.error("gTTS error: %s", exc)
            return None

    def to_mp3_file(self, text: str, path: str) -> bool:
        """Save MP3 to disk; return True on success."""
        if not GTTS_AVAILABLE:
            return False
        try:
            gTTS(text=text, lang=self._gtts_lang(), slow=self.slow).save(path)
            return True
        except Exception as exc:
            logger.error("gTTS save error: %s", exc)
            return False

    # ── pyttsx3 ──────────────────────────────────────────────────────────────
    def speak_sync(self, text: str):
        """Speak text synchronously via system TTS (pyttsx3)."""
        if not PYTTSX3_AVAILABLE:
            logger.warning("pyttsx3 unavailable; skipping speech.")
            return
        with self._engine_lock:
            try:
                engine = pyttsx3.init()
                engine.setProperty("rate",   150)
                engine.setProperty("volume", 1.0)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
            except Exception as exc:
                logger.error("pyttsx3 error: %s", exc)

    def speak_async(self, text: str):
        """Speak text asynchronously (non-blocking)."""
        t = threading.Thread(target=self.speak_sync, args=(text,), daemon=True)
        t.start()

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _gtts_lang(self) -> str:
        lang_map = {"en": "en", "te": "te", "hi": "hi", "ta": "ta"}
        return lang_map.get(self.language, "en")


# ── Module-level singletons ───────────────────────────────────────────────────
_stt: Optional[SpeechToText]  = None
_tts: Optional[TextToSpeech]  = None


def get_stt(language: str = "en-IN") -> SpeechToText:
    global _stt
    if _stt is None or _stt.language != language:
        _stt = SpeechToText(language=language)
    return _stt


def get_tts(language: str = "en") -> TextToSpeech:
    global _tts
    if _tts is None or _tts.language != language:
        _tts = TextToSpeech(language=language)
    return _tts
