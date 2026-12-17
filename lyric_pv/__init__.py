"""lyric-pv: timed lyrics + audio -> kinetic-typography lyric video (CPU only)."""
from .beats import BeatGrid, detect_beats, load_audio
from .lyrics import Line, parse_lyrics
from .render import Renderer

__all__ = ["BeatGrid", "Line", "Renderer", "detect_beats", "load_audio", "parse_lyrics"]
__version__ = "0.1.0"
