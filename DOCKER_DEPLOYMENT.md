# Docker Image Deployment Guide (No Git Required)

This guide shows you how to deploy using a pre-built Docker image directly to Render without using Git.

## Step 1: Push Docker Image to Docker Hub

### Prerequisites
- Docker Hub account (create one at https://hub.docker.com)
- Docker installed and running

### Build and Push the Image

1. **Log in to Docker Hub**
   ```bash
   docker login
   ```
   Enter your Docker Hub username and password when prompted.

2. **Build the image with your Docker Hub username**
   ```bash
   docker build --platform linux/amd64 -t YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest .
   ```
   Replace `YOUR_DOCKERHUB_USERNAME` with your actual Docker Hub username.

3. **Tag the image (if you haven't already)**
   ```bash
   docker tag ai-datasheet-generator:latest YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
   ```

4. **Push the image to Docker Hub**
   ```bash
   docker push YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
   ```

   This will upload your image to Docker Hub. The first push may take several minutes depending on your internet connection.

5. **Verify the image was pushed**
   - Go to https://hub.docker.com
   - Check your repositories - you should see `ai-datasheet-generator`

## Step 2: Deploy to Render Using Docker Image

### Option A: Deploy via Render Dashboard (Recommended)

1. **Log in to Render**
   - Go to https://render.com
   - Sign in or create an account

2. **Create New Web Service**
   - Click "New +" in the top right
   - Select "Web Service"

3. **Configure the Service**
   - **Name**: `ai-datasheet-generator` (or your preferred name)
   - **Environment**: Select "Docker"
   - **Region**: Choose your preferred region (e.g., Oregon)
   - **Plan**: Select at least "Starter"

4. **Configure Docker Image**
   - In the "Public Docker Repository" section, enter:
     ```
     YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
     ```
   - Replace `YOUR_DOCKERHUB_USERNAME` with your Docker Hub username
   - **Important**: Make sure your Docker Hub repository is **public** (or configure private registry access)

5. **Set Environment Variables**
   Click "Advanced" and add:
   - `OPENAI_API_KEY` = `your_openai_api_key_here`
   - `GEMINI_API_KEY` = `your_gemini_api_key_here`
   - `STREAMLIT_SERVER_PORT` = `8501`
   - `STREAMLIT_SERVER_ADDRESS` = `0.0.0.0`
   - `STREAMLIT_SERVER_HEADLESS` = `true`

6. **Health Check** (Optional)
   - Health Check Path: `/_stcore/health`

7. **Deploy**
   - Click "Create Web Service"
   - Render will pull your Docker image and deploy it
   - Wait for deployment to complete (usually 2-5 minutes)

8. **Access Your Application**
   - Once deployed, Render will provide a URL
   - Example: `https://ai-datasheet-generator.onrender.com`

### Option B: Deploy Using Private Registry (If Image is Private)

If your Docker image is private, you need to configure Render with Docker Hub credentials:

1. **Get Docker Hub Access Token**
   - Go to Docker Hub → Account Settings → Security
   - Create a new access token

2. **Configure Registry in Render**
   - In Render dashboard → Account Settings → Integrations
   - Add Docker Hub registry with your credentials
   - Use the access token as the password

3. **Deploy as Above**
   - Use the same steps as Option A
   - Render will authenticate using your configured credentials

## Updating Your Deployment

When you make changes and want to deploy a new version:

1. **Rebuild the image locally**
   ```bash
   docker build --platform linux/amd64 -t YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest .
   ```

2. **Push the new version**
   ```bash
   docker push YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
   ```

3. **Redeploy on Render**
   - Go to your service in Render dashboard
   - Click "Manual Deploy" → "Deploy latest image"
   - Render will pull the latest image and redeploy

## Quick Reference Commands

```bash
# Login to Docker Hub
docker login

# Build the image
docker build --platform linux/amd64 -t YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest .

# Push to Docker Hub
docker push YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest

# Verify image size and details
docker images YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
```

## Docker Image Reference for Render

When creating the service in Render, use this format:

**Public Repository:**
```
YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:latest
```

**Specific Version Tag:**
```
YOUR_DOCKERHUB_USERNAME/ai-datasheet-generator:v1.0.0
```

## Troubleshooting

### Image Not Found
- Verify the image name matches exactly (case-sensitive)
- Check that the image is public (or registry is configured for private images)
- Verify you're logged in to Docker Hub

### Build Failures
- Ensure Docker is running: `docker ps`
- Check Docker Hub login: `docker info`
- Verify platform: The image must be built for `linux/amd64`

### Deployment Issues
- Check Render logs in the dashboard
- Verify all environment variables are set
- Ensure port 8501 is accessible
- Check health check endpoint is working

### Updating Issues
- Make sure you've pushed the latest version to Docker Hub
- Use "Manual Deploy" in Render to force a new pull
- Check that you're using the correct image tag

## Alternative Container Registries

You can also use other container registries:
- **GitHub Container Registry (ghcr.io)**
- **Amazon ECR**
- **Google Container Registry**
- **Azure Container Registry**

Configure them similarly in Render's registry settings.

## Notes

- Docker Hub free tier allows unlimited public images
- Private images require a paid plan or use of other registries
- Image updates require manual redeployment in Render (or use webhooks)
- Always tag your images with version numbers for better control

