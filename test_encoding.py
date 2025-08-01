import imageio_ffmpeg as ffmpeg
import subprocess

input_file = "./media/fubiz_3586068162103947832.mp4"
output_file = "output.mp4"

# Build FFmpeg command
ffmpeg_cmd = [
    ffmpeg.get_ffmpeg_exe(),
    "-i", input_file,
    "-c:v", "libx264",
    "-preset", "fast",
    "-crf", "22",
    "-c:a", "aac",
    "-b:a", "128k",
    output_file
]

# Run FFmpeg command
subprocess.run(ffmpeg_cmd, check=True)