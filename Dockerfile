# Use AMD64 architecture explicitly
FROM --platform=linux/amd64 python:3.12.2-slim

# Set working directory
WORKDIR /app

# Install system dependencies for PDF processing and image handling
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    poppler-utils \
    libpoppler-dev \
    libpoppler-cpp-dev \
    build-essential \
    wget \
    curl \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install opencv-python-headless first to prevent GUI version installation
RUN pip install --no-cache-dir opencv-python-headless

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Force remove opencv-python if it was installed and ensure headless version
RUN pip uninstall -y opencv-python opencv-contrib-python && \
    pip install --no-cache-dir --force-reinstall opencv-python-headless || true

# Copy application files
COPY . .

# Expose Streamlit port
EXPOSE 8501

# Set environment variables for Streamlit
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Health check
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Run the Streamlit app
CMD ["streamlit", "run", "app2.py", "--server.port=8501", "--server.address=0.0.0.0"]

