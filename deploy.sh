#!/bin/bash

# Docker Deployment Script for AI Datasheet Generator
# This script builds and pushes the Docker image to Docker Hub

set -e  # Exit on error

# Configuration
DOCKER_USERNAME="${DOCKER_USERNAME:-}"
IMAGE_NAME="ai-datasheet-generator"
TAG="${TAG:-latest}"
PLATFORM="linux/amd64"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== Docker Image Deployment Script ===${NC}\n"

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}Error: Docker is not running. Please start Docker and try again.${NC}"
    exit 1
fi

# Get Docker Hub username
if [ -z "$DOCKER_USERNAME" ]; then
    echo -e "${YELLOW}Enter your Docker Hub username:${NC}"
    read DOCKER_USERNAME
fi

if [ -z "$DOCKER_USERNAME" ]; then
    echo -e "${RED}Error: Docker Hub username is required.${NC}"
    exit 1
fi

# Full image name
FULL_IMAGE_NAME="${DOCKER_USERNAME}/${IMAGE_NAME}:${TAG}"

echo -e "${GREEN}Configuration:${NC}"
echo "  Docker Hub Username: $DOCKER_USERNAME"
echo "  Image Name: $IMAGE_NAME"
echo "  Tag: $TAG"
echo "  Platform: $PLATFORM"
echo "  Full Image: $FULL_IMAGE_NAME"
echo ""

# Check if logged in to Docker Hub
echo -e "${YELLOW}Checking Docker Hub login...${NC}"
if ! docker info | grep -q "Username"; then
    echo -e "${YELLOW}You are not logged in to Docker Hub.${NC}"
    echo "Please login:"
    docker login
fi

# Build the image
echo -e "\n${GREEN}Building Docker image...${NC}"
echo "Command: docker build --platform $PLATFORM -t $FULL_IMAGE_NAME ."
docker build --platform $PLATFORM -t "$FULL_IMAGE_NAME" .

if [ $? -ne 0 ]; then
    echo -e "${RED}Build failed!${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Build successful!${NC}"

# Ask for confirmation before pushing
echo ""
read -p "Do you want to push this image to Docker Hub? (y/N): " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${YELLOW}Image built but not pushed. You can push it later with:${NC}"
    echo "  docker push $FULL_IMAGE_NAME"
    exit 0
fi

# Push the image
echo -e "\n${GREEN}Pushing image to Docker Hub...${NC}"
echo "This may take several minutes depending on your internet connection..."
docker push "$FULL_IMAGE_NAME"

if [ $? -ne 0 ]; then
    echo -e "${RED}Push failed!${NC}"
    exit 1
fi

echo -e "\n${GREEN}✓ Image successfully pushed to Docker Hub!${NC}\n"

echo -e "${GREEN}Next steps to deploy on Render:${NC}"
echo "1. Go to https://render.com"
echo "2. Create a new Web Service"
echo "3. Select 'Docker' as the environment"
echo "4. Use this image: ${FULL_IMAGE_NAME}"
echo "5. Set environment variables (OPENAI_API_KEY, GEMINI_API_KEY)"
echo "6. Deploy!"
echo ""
echo -e "${GREEN}Image URL for Render:${NC}"
echo "  ${FULL_IMAGE_NAME}"
echo ""

