"""Compose a silent demo from stills or clips, optionally with a narration track."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def render(inputs, output, seconds=4, audio=None):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        clips = []
        for i, source in enumerate(inputs):
            path = Path(source).resolve(strict=True)
            still = path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")
            flags = ["-loop", "1", "-t", str(seconds)] if still else []
            scale = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *flags, "-i", str(path), "-an", "-vf", scale,
                            "-pix_fmt", "yuv420p", "-c:v", "libx264", str(root / f"{i}.mp4")], check=True)
            clips.append(f"file '{i}.mp4'")
        playlist = root / "clips.txt"
        playlist.write_text("\n".join(clips), encoding="ascii")
        sound = ["-i", str(Path(audio).resolve(strict=True)), "-map", "0:v", "-map", "1:a",
                 "-af", "apad", "-shortest", "-c:a", "aac"] if audio else []
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "concat", "-i", str(playlist),
                        *sound, "-c:v", "copy", "-movflags", "+faststart", str(Path(output).resolve())], check=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output")
    cli.add_argument("inputs", nargs="+")
    cli.add_argument("--seconds", type=float, default=4)
    cli.add_argument("--audio")
    render(**vars(cli.parse_args()))
