FROM python:3.11-slim

# Install FFmpeg and opus (required for Discord voice)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg libopus0 && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot code
COPY music_bot.py .

# Create temp audio directory
RUN mkdir -p temp_audio

# Expose health check port
EXPOSE 10000

CMD ["python", "music_bot.py"]
