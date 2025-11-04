# Advanced Energy Datasheet Generator V5.0

## 🎨 New in Version 5.0: Complete UI Redesign & Branding

### Major Updates

#### 1. **Advanced Energy Corporate Branding**
- Full rebranding with Advanced Energy orange color scheme (#E85D25)
- Subdued, professional orange tones (not overly bright)
- Advanced Energy logo prominently displayed in header
- Corporate white background with orange accent bars

#### 2. **Professional Header Design**
- White background with orange accent bars on sides
- Advanced Energy logo (120px) positioned on left
- Centered title: "Datasheet Generator"
- Balanced layout with invisible spacer for perfect centering
- Professional tagline: "Professional datasheet creation tool for power supply products"

#### 3. **Redesigned Sidebar**
- White background with orange accent bars (matching header)
- Dark text for better readability
- Orange headers for section titles
- Clean, professional appearance
- Collapsible sections for better organization

#### 4. **AI Technology Hidden**
- All AI/ML references removed from user-facing text
- "Custom model" terminology used instead of OpenAI/Gemini
- Professional, proprietary software appearance
- No external technology providers mentioned

#### 5. **Modern UI Components**
- Clean white step cards with orange left border
- Hover effects with orange shadows
- Smooth animations and transitions
- Professional gradient backgrounds
- Uniform image boxes with orange hover borders

#### 6. **Image Management Improvements**
- Uniform 200px image boxes for consistency
- Orange hover borders (#E85D25)
- Click-to-expand functionality via popovers
- Clean wizard interface with orange progress indicators
- Better visual hierarchy

---

## 🚀 Features

### Core Functionality
- **PDF Analysis**: Upload reference datasheets for structure analysis
- **Content Generation**: Create new datasheets from templates
- **Manual Image Positioning**: Wizard-based interface for precise image placement
- **Professional Output**: Advanced Energy branded PDF generation

### Workflow Options
1. **Standard (AI) Mode**: Automatic content generation with AI-powered image placement
2. **Manual Positioning Mode**: Step-by-step wizard for manual image control

### Manual Positioning Wizard
- **Step 1**: Select header image
- **Step 2**: Exclude unwanted images
- **Step 3**: Assign images to sections
- **Step 4**: Review and build PDF

---

## 📋 Installation

### Prerequisites
- Python 3.8+
- OpenAI API Key
- Google Gemini API Key

### Setup

1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

2. **Configure API Keys**

Create a `.env` file in the project root:
```bash
OPENAI_API_KEY=your_openai_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
```

3. **Run the Application**
```bash
streamlit run app2.py
```

The application will open in your default browser at `http://localhost:8501`

### Docker Installation (Alternative)

Build and run with Docker:

```bash
# Build the image
docker build --platform linux/amd64 -t ai-datasheet-generator:latest .

# Run the container
docker run -p 8501:8501 \
  -e OPENAI_API_KEY="your_openai_key" \
  -e GEMINI_API_KEY="your_gemini_key" \
  ai-datasheet-generator:latest
```

---

## 🚀 Deployment

### Deploy to Render (Using Docker Image - No Git Required)

**Quick Start:**

1. **Push Docker image to Docker Hub:**
   ```bash
   # Login to Docker Hub
   docker login
   
   # Build and push (replace YOUR_USERNAME with your Docker Hub username)
   ./deploy.sh
   # Or manually:
   docker build --platform linux/amd64 -t YOUR_USERNAME/ai-datasheet-generator:latest .
   docker push YOUR_USERNAME/ai-datasheet-generator:latest
   ```

2. **Deploy on Render:**
   - Go to https://render.com
   - Create new Web Service
   - Select "Docker" environment
   - Enter your image: `YOUR_USERNAME/ai-datasheet-generator:latest`
   - Set environment variables (OPENAI_API_KEY, GEMINI_API_KEY)
   - Deploy!

**Detailed Instructions:**
- See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for complete Docker image deployment guide
- See [DEPLOYMENT.md](DEPLOYMENT.md) for Git-based deployment (alternative method)

---

## 🎨 Color Scheme

### Advanced Energy Brand Colors
- **Primary Orange**: #E85D25
- **Light Orange**: #F07C3C
- **Background**: #fafafa
- **Text Dark**: #2d3748
- **Text Gray**: #718096
- **Border**: #e2e8f0

### Usage
- Headers: Orange gradient backgrounds
- Accent bars: 6-8px orange strips on sides
- Hover effects: Orange borders and shadows
- Progress bars: Orange gradients
- Active states: Orange highlights

---

## 📁 Project Structure

```
AI_Datasheet_Generator_V5/
├── app2.py                              # Main application
├── wizard_positioning.py                # Manual image positioning wizard
├── requirements.txt                     # Python dependencies
├── .gitignore                          # Git ignore rules
├── blue_geometric_header.png           # Footer header image
├── Advanced_Energy-Logo.wine.svg       # Company logo
└── README.md                           # This file
```

---

## 🔧 Configuration

### Image Filters (Sidebar)
- **Min Image Width**: 50-500px (default: 50px)
- **Min Image Height**: 50-500px (default: 50px)
- **Min File Size**: 0-100KB (default: 0KB)

### PDF Branding (Sidebar)
- **Product Series**: ARTESYN (customizable)
- **Company Name**: Advanced Energy Industries, Inc.

### Header Image Selection
- Choose which extracted image appears in the PDF header
- Preview available images before selection

---

## 📖 Usage Guide

### Standard Workflow

1. **Upload Reference PDF**
   - Click "Choose a PDF file"
   - System analyzes structure, text, and images

2. **Generate Content**
   - Enter target product model name (e.g., LCM900)
   - Click "⚡ Generate Content"
   - Wait for processing (typically 1-2 minutes)

3. **Edit & Review**
   - **Text Editor**: Edit generated markdown content
   - **Image Caption Editor**: Customize captions, exclude images

4. **Build Final PDF**
   - Click "🎨 Build Final PDF"
   - Download the generated datasheet

### Manual Positioning Workflow

1. **Enable Manual Mode**
   - Check "Manual Image Positioning" after content generation

2. **Step 1: Select Header**
   - Choose which image appears in the PDF header
   - Click "Use as Header" on desired image

3. **Step 2: Exclude Images**
   - Click unwanted images to exclude
   - Header image is automatically protected
   - Quick actions: "Include All" or "Exclude All"

4. **Step 3: Assign Images**
   - Navigate through sections one by one
   - Click "➕ Add" to assign images to current section
   - Multiple images per section supported
   - Click "🗑️ Remove" to unassign

5. **Step 4: Review & Build**
   - Review all assignments
   - Click "📄 Build PDF Now"
   - Download generated datasheet

---

## 🎯 Key Features Explained

### Adaptive Font Sizing
- Automatically adjusts "AT A GLANCE" box font size
- Ensures content fits on first page
- Reduces font by 0.5pt increments as needed
- Minimum scale: 70% of original size

### Dynamic Box Titles
- Supports both "AT A GLANCE" and "DATA SHEET" layouts
- Automatically detects source PDF structure
- Preserves original layout style

### Safety & Compliance Handling
- Automatically detects duplicate Safety & Compliance sections
- Prevents duplication when content is in "AT A GLANCE" box
- Intelligent section skipping logic

### Image Color Correction
- Converts CMYK, Grayscale, and Palette images to RGB
- Fixes warning box rendering issues
- Ensures proper image display in generated PDFs

---

## 🐛 Troubleshooting

### API Key Errors
**Problem**: "API key not found" error
**Solution**: Create `.env` file with valid API keys

### PDF Generation Fails
**Problem**: PDF build fails or looks incomplete
**Solution**: 
- Check that source PDF has readable text
- Ensure images are extracted successfully
- Verify model name is correct

### Images Not Appearing
**Problem**: Images missing from generated PDF
**Solution**:
- Check image exclusion settings
- Verify images meet size filters (min width/height)
- Ensure images are assigned in manual mode

### Slow Generation
**Problem**: Content generation takes too long
**Solution**:
- This is normal (uses multiple AI models)
- Standard generation: 1-2 minutes
- Complex PDFs: 3-5 minutes
- Don't refresh page during generation

---

## 📊 Technical Stack

- **Frontend**: Streamlit
- **PDF Processing**: PyMuPDF (fitz), pdf2docx
- **PDF Generation**: ReportLab
- **Image Processing**: Pillow (PIL)
- **AI Models**: OpenAI GPT-4o, Google Gemini Pro 1.5
- **Styling**: Custom CSS with Advanced Energy branding

---

## 🔒 Security Notes

- API keys stored in `.env` file (not committed to git)
- All AI processing done through secure APIs
- No data stored permanently
- Session-based state management

---

## 📝 Version History

### V5.0 (Current)
- Complete UI redesign with Advanced Energy branding
- Subdued orange color scheme
- White backgrounds with orange accent bars
- Advanced Energy logo in header (120px)
- Sidebar redesign with white background
- All AI references hidden
- Improved visual hierarchy
- Better readability and professional appearance

### V4.0
- Adaptive font sizing for AT A GLANCE boxes
- Dynamic box title support (AT A GLANCE vs DATA SHEET)
- Image color mode conversion for proper rendering
- Enhanced Gemini prompt for complete content generation
- .gitignore file added

### V3.0
- Fixed Safety & Compliance section duplication
- Enhanced section detection and skipping logic
- Improved first-page layout consistency

### V2.0
- Wizard-based manual image positioning
- Step-by-step interface
- Image exclusion controls
- Header image selection
- Fixed blue geometric header path issue

### V1.0
- Initial release with basic functionality

---

## 🆘 Support

For issues or questions, please refer to:
- Code comments in `app2.py`
- Function docstrings
- This README

---

## 📄 License

Proprietary - Advanced Energy Industries, Inc.

---

**Advanced Energy Datasheet Generator V5.0**
*Professional datasheet creation tool for power supply products*

