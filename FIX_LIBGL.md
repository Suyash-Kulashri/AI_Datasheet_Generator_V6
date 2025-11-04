# Fix for libGL.so.1 Error

## Problem
```
ImportError: libGL.so.1: cannot open shared object file: No such file or directory
```

This error occurs because OpenCV (opencv-python) and matplotlib require OpenGL libraries for graphics operations, which were missing from the Docker image.

## Solution Applied

### 1. Updated Dockerfile
Added the following system libraries:
- `libgl1-mesa-glx` - Provides libGL.so.1 (OpenGL library)
- `libglib2.0-0` - GLib library
- `libsm6` - X11 Session Management library
- `libxext6` - X11 miscellaneous extension library
- `libxrender-dev` - X11 Render extension library
- `libgomp1` - OpenMP support library (for OpenCV)
- `curl` - For health check endpoint

### 2. Updated app2.py
Added explicit matplotlib backend configuration:
```python
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for headless operation
import matplotlib.pyplot as plt
```

This ensures matplotlib uses the Agg backend which doesn't require a display.

### 3. Environment Variables Added
- `MPLBACKEND=Agg` - Forces matplotlib to use non-interactive backend
- `OPENCV_DISABLE_OMP_THREADS=1` - Optimizes OpenCV for headless operation

## Rebuild and Redeploy

### Step 1: Rebuild the Docker Image
```bash
docker build --platform linux/amd64 -t YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest .
```

### Step 2: Push to Docker Hub
```bash
docker push YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
```

### Step 3: Redeploy on Render
1. Go to your Render service dashboard
2. Click "Manual Deploy" → "Deploy latest image"
3. Render will pull the updated image and redeploy

Or use the automated script:
```bash
./deploy.sh
```

## Verification

After deployment, the application should start without the libGL.so.1 error. You can verify by:
1. Checking Render logs - should show no ImportError
2. Accessing the application URL
3. Testing features that use matplotlib or OpenCV

## Additional Notes

- The image size may increase slightly due to additional libraries (~50-100MB)
- All libraries are essential for headless graphics operations
- The Agg backend is the recommended backend for server environments without displays


