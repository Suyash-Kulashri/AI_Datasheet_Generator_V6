# Deployment Guide

## ⚠️ Two Deployment Methods

### Method 1: Deploy via Docker Image (No Git Required) - **RECOMMENDED**
See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for detailed instructions on deploying directly from a Docker image.

### Method 2: Deploy via Git Repository (Below)
This method builds from source on Render.

---

## Docker Deployment (Local Testing)

### Building the Docker Image (AMD64)

The project includes a Dockerfile optimized for AMD64 architecture. To build the image:

```bash
docker build --platform linux/amd64 -t ai-datasheet-generator:latest .
```

### Running Locally with Docker

```bash
docker run -p 8501:8501 \
  -e OPENAI_API_KEY="your_openai_key" \
  -e GEMINI_API_KEY="your_gemini_key" \
  ai-datasheet-generator:latest
```

Access the application at `http://localhost:8501`

### Environment Variables

Required environment variables:
- `OPENAI_API_KEY` - Your OpenAI API key
- `GEMINI_API_KEY` - Your Google Gemini API key

See `env.example` for a template.

## Deploying to Render

### Prerequisites
1. A Render account (https://render.com)
2. Your code pushed to a GitHub repository
3. API keys ready (OpenAI and Gemini)

### Step-by-Step Deployment

1. **Connect Your Repository**
   - Log in to Render
   - Click "New +" and select "Web Service"
   - Connect your GitHub account and select this repository

2. **Configure the Service**
   - **Name**: `ai-datasheet-generator` (or your preferred name)
   - **Region**: Choose your preferred region
   - **Branch**: `main` (or your default branch)
   - **Runtime**: Docker
   - **Instance Type**: At least "Starter" (recommended)

3. **Set Environment Variables**
   In the Render dashboard, add the following environment variables:
   - `OPENAI_API_KEY` = `your_openai_api_key_here`
   - `GEMINI_API_KEY` = `your_gemini_api_key_here`

4. **Deploy**
   - Click "Create Web Service"
   - Render will automatically build and deploy your Docker image
   - Wait for the build to complete (first build may take 5-10 minutes)

5. **Access Your Application**
   - Once deployed, Render will provide a URL (e.g., `https://ai-datasheet-generator.onrender.com`)
   - Visit the URL to access your application

### Using render.yaml (Alternative Method)

This repository includes a `render.yaml` file for infrastructure-as-code deployment:

1. In your Render dashboard, go to "Blueprints"
2. Click "New Blueprint Instance"
3. Connect your repository
4. Render will automatically detect the `render.yaml` file
5. Add your environment variables when prompted
6. Click "Apply" to deploy

### Automatic Deployments

Render automatically deploys your application when you push changes to your repository's main branch.

### Health Checks

The application includes a health check endpoint at `/_stcore/health` that Render uses to monitor the service.

## Troubleshooting

### Build Failures
- Check that all dependencies in `requirements.txt` are valid
- Verify the Dockerfile syntax
- Check Render build logs for specific errors

### Runtime Errors
- Verify environment variables are set correctly
- Check application logs in the Render dashboard
- Ensure your instance type has sufficient memory (Streamlit apps can be memory-intensive)

### Performance Issues
- Consider upgrading to a higher instance type
- Enable disk caching for better performance
- Optimize your application code for memory usage

## Docker Image Details

**Base Image**: Python 3.12.2 (slim, AMD64)

**Installed System Dependencies**:
- tesseract-ocr (OCR functionality)
- poppler-utils (PDF processing)
- build-essential (compilation tools)

**Port**: 8501 (Streamlit default)

**Health Check**: HTTP check on `/_stcore/health`

## Production Considerations

1. **API Rate Limits**: Monitor your OpenAI and Gemini API usage
2. **Memory**: Streamlit apps can use significant memory; monitor usage
3. **Scaling**: Consider horizontal scaling for high traffic
4. **Secrets**: Never commit API keys to your repository
5. **Monitoring**: Use Render's built-in metrics and logging

## Support

For issues related to:
- **Docker**: Check Docker logs with `docker logs <container_id>`
- **Render**: Check Render's application logs in the dashboard
- **Application**: Check the application code and dependencies

