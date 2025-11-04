import streamlit as st
from dotenv import load_dotenv
import os
import PyPDF2
from pdf2image import convert_from_bytes
import io
import re
import traceback
import google.generativeai as genai
from openai import OpenAI
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import BaseDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image as RLImage, Frame, PageTemplate, FrameBreak, NextPageTemplate, PageBreak, SimpleDocTemplate
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.pdfgen import canvas
from docx import Document
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from pdf2docx import Converter
import tempfile
import os
import json
import base64
import matplotlib.pyplot as plt
import fitz  # PyMuPDF

# --- Load Environment Variables & API Config ---
load_dotenv()

# --- IMAGE POSITIONING WORKFLOW FUNCTIONS ---

def add_image_positioning_workflow():
    """Add the image positioning workflow to the existing app."""
    
    # Check if we're in the positioning step
    if 'workflow_mode' not in st.session_state:
        st.session_state.workflow_mode = 'standard'  # 'standard' or 'positioning'
    
    # Initialize image positioning session state
    if 'image_positions' not in st.session_state:
        st.session_state.image_positions = {}
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 0
    if 'pdf_pages' not in st.session_state:
        st.session_state.pdf_pages = []
    if 'pdf_without_images' not in st.session_state:
        st.session_state.pdf_without_images = None
    
    # Add workflow mode selector
    st.subheader("🔄 Image Positioning Mode")
    with st.container():
        workflow_mode = st.radio(
            "Choose image placement method:",
            ["Standard (AI Image Placement)", "Manual Image Positioning"],
            index=0 if st.session_state.workflow_mode == 'standard' else 1
        )
        
        # Convert radio selection to session state value
        if workflow_mode == "Manual Image Positioning":
            new_mode = 'manual'
        else:
            new_mode = 'standard'
        
        if new_mode != st.session_state.workflow_mode:
            st.session_state.workflow_mode = new_mode
            st.rerun()
    
    # If in positioning mode, show the positioning interface
    if st.session_state.workflow_mode == 'manual':
        st.success("✅ Manual Image Positioning Mode Selected!")
        render_manual_positioning_interface()
    else:
        st.info("ℹ️ Standard AI Image Placement Mode - images will be placed automatically")

def render_manual_positioning_interface():
    """Render the manual image positioning interface"""
    
    st.header("🎯 Manual Image Positioning")
    st.markdown("Assign images to sections using simple dropdowns")
    
    # Check if we have the required data
    if 'markdown_content' not in st.session_state:
        st.warning("Please generate content first using the 'Generate AI Content' button.")
        return
    
    # Import the wizard positioning component
    try:
        from wizard_positioning import render_wizard_interface
        
        # Render the wizard interface
        render_wizard_interface()
        
        # Check if PDF build was triggered
        if st.session_state.get('trigger_pdf_build', False):
            # Reset the trigger
            st.session_state.trigger_pdf_build = False
            
            # Generate the PDF
            st.info("🔄 Building PDF with positioned images...")
            
            with tempfile.TemporaryDirectory() as temp_dir:
                pdf_buffer = io.BytesIO()
                
                # Get model name and settings
                model_name = st.session_state.get('user_input', 'Unknown Model')
                branding_settings = st.session_state.get('branding_settings', {
                    'product_series': 'ARTESYN',
                    'company_name': 'Advanced Energy Industries, Inc.'
                })
                
                # Extract power rating from model name
                import re
                numbers = re.findall(r'\d+', model_name)
                power_rating = numbers[0] if numbers else '300'
                
                # Create PDF builder
                doc = LCMStylePDFBuilder(
                    pdf_buffer,
                    model_name=model_name,
                    power_rating=power_rating,
                    product_series=branding_settings['product_series'],
                    company_name=branding_settings['company_name'],
                    extracted_images=st.session_state.extracted_images,
                    pagesize=letter,
                    edited_captions=st.session_state.get('edited_captions', {}),
                    image_labels=st.session_state.get('image_labels', {}),
                    excluded_images=st.session_state.get('excluded_images', set()),
                    source_text=st.session_state.get('pdf_text', ''),
                    header_image_index=st.session_state.get('header_image_index', 0),
                    source_structure=st.session_state.get('source_structure', {}),
                    exact_structure=st.session_state.get('exact_structure')
                )
                
                # Build the PDF
                pdf_data = doc.build_pdf(st.session_state.markdown_content, temp_dir)
                
                # Store in session state
                st.session_state.pdf_data = pdf_data
                
                # Generate filename
                safe_model_name = model_name.lower().replace(' ', '_').replace('/', '_')
                st.session_state.filename = f"{safe_model_name}_datasheet.pdf"
                
                st.success("✅ PDF generated successfully!")
                st.rerun()
        
        # Show download button if PDF exists
        if 'pdf_data' in st.session_state and st.session_state.pdf_data:
            st.divider()
            st.subheader("📥 Download Generated PDF")
            
            filename = st.session_state.get('filename', 'datasheet.pdf')
            st.download_button(
                label=f"⬇️ Download {filename}",
                data=st.session_state.pdf_data,
                file_name=filename,
                mime="application/pdf",
                use_container_width=True,
                type="primary"
            )
            
            # Show preview info
            st.info(f"📄 PDF size: {len(st.session_state.pdf_data) / 1024:.1f} KB")
        
    except ImportError as e:
        st.error(f"Wizard positioning component not available: {e}")
        st.info("Please ensure wizard_positioning.py is in the same directory as app2.py")
    except Exception as e:
        st.error(f"Error in wizard positioning: {e}")
        import traceback
        with st.expander("🐛 Error Details"):
            st.code(traceback.format_exc())

def render_fallback_interface():
    """Fallback interface if the HTML component is not available"""
    
    # Create two columns
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📝 Content with Image Insertion Points")
        render_content_with_insertion_points()
    
    with col2:
        st.subheader("🖼️ Available Images")
        render_image_palette()
    
    # Control panel
    st.divider()
    render_positioning_controls()

def render_content_with_insertion_points():
    """Render the content with insertion points after each paragraph"""
    
    if 'markdown_content' not in st.session_state:
        return
    
    content = st.session_state.markdown_content
    paragraphs = content.split('\n\n')
    
    st.markdown("**Click 'Insert Image' after any paragraph to add an image:**")
    
    for i, paragraph in enumerate(paragraphs):
        if paragraph.strip():
            # Display the paragraph
            st.markdown(paragraph)
            
            # Check if there's already an image after this paragraph
            paragraph_key = f"paragraph_{i}"
            has_image = paragraph_key in st.session_state.image_positions
            
            # Create insertion point
            col1, col2, col3 = st.columns([3, 1, 1])
            
            with col1:
                if has_image:
                    img_info = st.session_state.image_positions[paragraph_key]
                    img_index = img_info['image_index']
                    st.success(f"✅ Image {img_index + 1} inserted here")
                else:
                    st.info("📷 Click to insert image")
            
            with col2:
                if st.button(f"Insert Image", key=f"insert_{i}"):
                    show_image_selection_modal(i)
            
            with col3:
                if has_image:
                    if st.button(f"Remove", key=f"remove_{i}"):
                        remove_image_from_paragraph(i)
            
            st.divider()

def show_image_selection_modal(paragraph_index):
    """Show a modal to select which image to insert"""
    
    if not st.session_state.extracted_images:
        st.warning("No images available")
        return
    
    st.subheader(f"Select Image for Paragraph {paragraph_index + 1}")
    
    # Create image selection grid
    cols = st.columns(3)
    
    for i, img_data in enumerate(st.session_state.extracted_images):
        with cols[i % 3]:
            pil_image = Image.open(io.BytesIO(img_data['data']))
            st.image(pil_image, width=150, caption=f"Image {i+1}")
            
            if st.button(f"Select Image {i+1}", key=f"select_{paragraph_index}_{i}"):
                # Insert the image
                paragraph_key = f"paragraph_{paragraph_index}"
                st.session_state.image_positions[paragraph_key] = {
                    'image_index': i,
                    'paragraph_index': paragraph_index
                }
                st.success(f"Image {i+1} inserted after paragraph {paragraph_index + 1}")
                st.rerun()

def remove_image_from_paragraph(paragraph_index):
    """Remove image from a specific paragraph"""
    paragraph_key = f"paragraph_{paragraph_index}"
    if paragraph_key in st.session_state.image_positions:
        del st.session_state.image_positions[paragraph_key]
        st.success(f"Image removed from paragraph {paragraph_index + 1}")
        st.rerun()

def create_pdf_without_images(markdown_content, model_name, branding_settings):
    """Create a PDF with text content but no images"""
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=8,
        spaceBefore=12
    )
    
    # Add title
    story.append(Paragraph(f"{branding_settings['product_series']} {model_name}", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Process markdown content
    lines = markdown_content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        if not line:
            i += 1
            continue
        
        # Handle section headers
        if line.startswith('## '):
            content = line[3:].strip()
            story.append(Paragraph(content, heading_style))
            story.append(Spacer(1, 0.1*inch))
        
        # Handle image placeholders - replace with empty space
        elif line.startswith('[IMAGE:'):
            # Extract image info but don't add image
            story.append(Spacer(1, 0.3*inch))  # Space for image
            story.append(Paragraph(f"[Image placeholder]", styles['Normal']))
            story.append(Spacer(1, 0.1*inch))
        
        # Handle regular text
        else:
            if line:
                # Convert markdown formatting to ReportLab
                formatted_line = format_text_for_reportlab(line)
                story.append(Paragraph(formatted_line, styles['Normal']))
                story.append(Spacer(1, 0.05*inch))
        
        i += 1
    
    # Build PDF
    doc.build(story)
    pdf_data = pdf_buffer.getvalue()
    pdf_buffer.close()
    
    return pdf_data

def format_text_for_reportlab(text):
    """Convert markdown formatting to ReportLab tags"""
    # Convert bold **text** to <b>text</b>
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    # Convert italic *text* to <i>text</i>
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
    return text

def convert_pdf_to_images(pdf_data):
    """Convert PDF to images for preview"""
    pdf_document = fitz.open(stream=pdf_data, filetype="pdf")
    images = []
    
    for page_num in range(len(pdf_document)):
        page = pdf_document[page_num]
        # Render page to image
        mat = fitz.Matrix(2.0, 2.0)  # 2x zoom for better quality
        pix = page.get_pixmap(matrix=mat)
        img_data = pix.tobytes("png")
        
        # Convert to PIL Image
        pil_image = Image.open(io.BytesIO(img_data))
        images.append(pil_image)
    
    pdf_document.close()
    return images

def render_pdf_preview():
    """Render the PDF preview with drag-and-drop zones"""
    if not st.session_state.pdf_pages:
        return
    
    # Page navigation
    if len(st.session_state.pdf_pages) > 1:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col1:
            if st.button("◀️ Previous", disabled=st.session_state.current_page == 0):
                st.session_state.current_page = max(0, st.session_state.current_page - 1)
                st.rerun()
        with col2:
            st.write(f"Page {st.session_state.current_page + 1} of {len(st.session_state.pdf_pages)}")
        with col3:
            if st.button("Next ▶️", disabled=st.session_state.current_page >= len(st.session_state.pdf_pages) - 1):
                st.session_state.current_page = min(len(st.session_state.pdf_pages) - 1, st.session_state.current_page + 1)
                st.rerun()
    
    # Display current page
    current_page_img = st.session_state.pdf_pages[st.session_state.current_page]
    
    # Display the PDF page
    st.image(current_page_img, use_column_width=True, caption=f"Page {st.session_state.current_page + 1}")
    
    # Create drop zones
    create_drop_zones()

def create_drop_zones():
    """Create drop zones for image placement"""
    st.markdown("""
    <div style="margin-top: 10px;">
        <div style="background: rgba(0,255,0,0.1); border: 2px dashed #00ff00; padding: 20px; text-align: center; margin: 10px 0;">
            <strong>Drop Zone 1 - Top Section</strong><br>
            <small>Drag images here for top placement</small>
        </div>
        <div style="background: rgba(255,0,0,0.1); border: 2px dashed #ff0000; padding: 20px; text-align: center; margin: 10px 0;">
            <strong>Drop Zone 2 - Middle Section</strong><br>
            <small>Drag images here for middle placement</small>
        </div>
        <div style="background: rgba(0,0,255,0.1); border: 2px dashed #0000ff; padding: 20px; text-align: center; margin: 10px 0;">
            <strong>Drop Zone 3 - Bottom Section</strong><br>
            <small>Drag images here for bottom placement</small>
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_image_palette():
    """Render the palette of available images"""
    if not st.session_state.extracted_images:
        st.info("No images available")
        return
    
    st.markdown("**Available Images:**")
    
    for i, img_data in enumerate(st.session_state.extracted_images):
        with st.container():
            # Display image thumbnail
            pil_image = Image.open(io.BytesIO(img_data['data']))
            st.image(pil_image, width=200, caption=f"Image {i+1}")
            
            # Show if this image is already used
            used_in = []
            for key, pos in st.session_state.image_positions.items():
                if pos['image_index'] == i:
                    if 'paragraph' in key:
                        para_num = key.split('_')[1]
                        used_in.append(f"Paragraph {int(para_num) + 1}")
            
            if used_in:
                st.info(f"Used in: {', '.join(used_in)}")
            else:
                st.info("Available for use")
            
            st.divider()

def place_image_on_page(image_index, zone):
    """Place an image on the current page in the specified zone"""
    page_key = f"page_{st.session_state.current_page}"
    if page_key not in st.session_state.image_positions:
        st.session_state.image_positions[page_key] = {}
    
    st.session_state.image_positions[page_key][image_index] = {
        'zone': zone,
        'position': 'center'
    }
    
    st.success(f"Image {image_index + 1} placed in {zone} zone")
    st.rerun()

def remove_image_from_page(image_index):
    """Remove an image from the current page"""
    page_key = f"page_{st.session_state.current_page}"
    if page_key in st.session_state.image_positions:
        if image_index in st.session_state.image_positions[page_key]:
            del st.session_state.image_positions[page_key][image_index]
            st.success(f"Image {image_index + 1} removed from page")
            st.rerun()

def render_positioning_controls():
    """Render the positioning control panel"""
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔄 Clear All Images", use_container_width=True):
            st.session_state.image_positions = {}
            st.success("All image positions cleared!")
            st.rerun()
    
    with col2:
        if st.button("📄 Generate Final PDF", use_container_width=True, type="primary"):
            generate_final_pdf_with_positions()
    
    with col3:
        if st.button("⬇️ Download PDF", use_container_width=True):
            download_final_pdf()
    
    # Show summary
    if st.session_state.image_positions:
        st.info(f"📊 {len(st.session_state.image_positions)} images positioned")
    else:
        st.info("📊 No images positioned yet")

def reset_current_page():
    """Reset image positions for current page"""
    page_key = f"page_{st.session_state.current_page}"
    if page_key in st.session_state.image_positions:
        del st.session_state.image_positions[page_key]
    st.success("Page reset!")
    st.rerun()

def generate_final_pdf_with_positions():
    """Generate the final PDF with positioned images using the existing PDF builder"""
    st.info("Generating final PDF with positioned images...")
    
    if 'markdown_content' not in st.session_state:
        st.error("No content available to generate PDF")
        return
    
    # Use the existing PDF builder for proper styling
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_buffer = io.BytesIO()
            
            # Extract power rating from model name
            model_name = st.session_state.get('user_input', 'Unknown Model')
            power_rating = extract_power_rating_from_model(model_name)
            
            # Get branding settings
            branding_settings = st.session_state.get('branding_settings', {
                'product_series': 'ARTESYN',
                'company_name': 'Advanced Energy Industries, Inc.'
            })
            
            # Create the PDF using the existing builder
            doc = LCMStylePDFBuilder(
                pdf_buffer,
                model_name=model_name,
                power_rating=power_rating,
                product_series=branding_settings['product_series'],
                company_name=branding_settings['company_name'],
                extracted_images=st.session_state.extracted_images,
                pagesize=letter,
                edited_captions=st.session_state.get('edited_captions', {}),
                image_labels=st.session_state.get('image_labels', {}),
                excluded_images=st.session_state.get('excluded_images', set()),
                source_text=st.session_state.get('pdf_text', ''),
                header_image_index=st.session_state.get('header_image_index', 0),
                source_structure=st.session_state.get('source_structure', {}),
                exact_structure=st.session_state.get('exact_structure')
            )
            
            # Build the PDF with the existing system
            # First, modify the markdown content to include positioned images
            modified_content = add_positioned_images_to_content(
                st.session_state.markdown_content, 
                st.session_state.image_positions,
                st.session_state.extracted_images
            )
            
            pdf_data = doc.build_pdf(modified_content, temp_dir)
            
            st.session_state.final_pdf_data = pdf_data
            st.success("Final PDF generated with positioned images and full styling!")
            
    except Exception as e:
        st.error(f"Failed to generate PDF: {e}")
        # Fallback to simple PDF generation
        generate_simple_pdf()

def generate_simple_pdf():
    """Fallback simple PDF generation"""
    pdf_buffer = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buffer, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=8,
        spaceBefore=12
    )
    
    # Add title
    model_name = st.session_state.get('user_input', 'Unknown Model')
    branding_settings = st.session_state.get('branding_settings', {
        'product_series': 'ARTESYN',
        'company_name': 'Advanced Energy Industries, Inc.'
    })
    
    story.append(Paragraph(f"{branding_settings['product_series']} {model_name}", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Process content with images
    content = st.session_state.markdown_content
    paragraphs = content.split('\n\n')
    
    for i, paragraph in enumerate(paragraphs):
        if paragraph.strip():
            # Add the paragraph
            if paragraph.startswith('## '):
                content = paragraph[3:].strip()
                story.append(Paragraph(content, heading_style))
            else:
                formatted_line = format_text_for_reportlab(paragraph)
                story.append(Paragraph(formatted_line, styles['Normal']))
            
            story.append(Spacer(1, 0.1*inch))
            
            # Check if there's an image after this paragraph
            paragraph_key = f"paragraph_{i}"
            if paragraph_key in st.session_state.image_positions:
                img_info = st.session_state.image_positions[paragraph_key]
                img_index = img_info['image_index']
                
                # Add the image
                if img_index < len(st.session_state.extracted_images):
                    img_data = st.session_state.extracted_images[img_index]
                    
                    # Save image to temp file
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                        tmp_file.write(img_data['data'])
                        tmp_path = tmp_file.name
                    
                    try:
                        # Get image dimensions
                        pil_img = Image.open(tmp_path)
                        img_width, img_height = pil_img.size
                        aspect_ratio = img_height / img_width
                        
                        # Calculate display size
                        max_width = 5 * inch
                        display_width = min(max_width, 4 * inch)
                        display_height = display_width * aspect_ratio
                        
                        # Limit height
                        if display_height > 3 * inch:
                            display_height = 3 * inch
                            display_width = display_height / aspect_ratio
                        
                        # Add image
                        img = RLImage(tmp_path, width=display_width, height=display_height)
                        story.append(img)
                        story.append(Spacer(1, 0.1*inch))
                        
                    except Exception as e:
                        st.warning(f"Could not add image {img_index + 1}: {e}")
                    finally:
                        # Clean up temp file
                        try:
                            os.unlink(tmp_path)
                        except:
                            pass
    
    # Build PDF
    doc.build(story)
    pdf_data = pdf_buffer.getvalue()
    pdf_buffer.close()
    
    st.session_state.final_pdf_data = pdf_data
    st.success("Simple PDF generated with positioned images!")

def extract_power_rating_from_model(model_name):
    """Extract power rating from model name"""
    import re
    # Look for numbers in the model name
    numbers = re.findall(r'\d+', model_name)
    if numbers:
        return numbers[0]
    return '300'  # Default

def add_positioned_images_to_content(content, image_positions, extracted_images):
    """Add positioned images to the markdown content"""
    if not image_positions:
        return content
    
    paragraphs = content.split('\n\n')
    modified_paragraphs = []
    
    for i, paragraph in enumerate(paragraphs):
        if paragraph.strip():
            modified_paragraphs.append(paragraph)
            
            # Check if there's an image after this paragraph
            paragraph_key = f"paragraph_{i}"
            if paragraph_key in image_positions:
                img_info = image_positions[paragraph_key]
                img_index = img_info['image_index']
                
                # Add image placeholder to content
                if img_index < len(extracted_images):
                    img_filename = extracted_images[img_index]['filename']
                    modified_paragraphs.append(f"![Image {img_index + 1}]({img_filename})")
    
    return '\n\n'.join(modified_paragraphs)

def download_final_pdf():
    """Download the final PDF"""
    if 'final_pdf_data' in st.session_state:
        st.download_button(
            label="⬇️ Download Final PDF",
            data=st.session_state.final_pdf_data,
            file_name="positioned_datasheet.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    else:
        st.warning("Please generate the final PDF first")

# ==========================================
# HYBRID API CONFIGURATION (Option A)
# ==========================================
# • OpenAI GPT-4o: Vision/image analysis (best technical accuracy)
# • Gemini Pro 1.5: Text generation (2M token context, cost-effective)
# • Cost: ~$0.10-0.20 per datasheet
# • Quality: 85-90% accuracy
# ==========================================

# Configure OpenAI API (for vision/image analysis with GPT-4o)
openai_api_key = os.getenv("OPENAI_API_KEY")
if not openai_api_key:
    st.error("OpenAI API key not found. Please set OPENAI_API_KEY in your .env file.")
    st.stop()
try:
    openai_client = OpenAI(api_key=openai_api_key)
except Exception as e:
    st.error(f"Failed to configure OpenAI API: {e}")
    st.stop()

# Configure Gemini API (for text generation with large context window)
gemini_api_key = os.getenv("GEMINI_API_KEY")
if not gemini_api_key:
    st.error("Gemini API key not found. Please set GEMINI_API_KEY in your .env file.")
    st.stop()
try:
    genai.configure(api_key=gemini_api_key)
    # Use Gemini Pro for PRODUCTION - more reliable and complete generation
    # Using basic model name that works with all API versions
    gemini_model = genai.GenerativeModel('gemini-2.0-flash-exp')
except Exception as e:
    st.error(f"Failed to configure Gemini API: {e}")
    st.stop()

# --- Page Setup (Advanced Energy Branding) ---
st.set_page_config(layout="wide", page_title="Advanced Energy Datasheet Generator", page_icon="⚡")

# Read and encode the Advanced Energy logo
import base64
logo_path = os.path.join(os.path.dirname(__file__), "Advanced_Energy-Logo.wine.svg")
if os.path.exists(logo_path):
    with open(logo_path, "rb") as f:
        logo_data = base64.b64encode(f.read()).decode()
    logo_html = f'<img src="data:image/svg+xml;base64,{logo_data}" class="app-header-logo" alt="Advanced Energy">'
else:
    logo_html = '<span style="font-size: 3rem; color: #E85D25;">⚡</span>'

# Advanced Energy Header with Logo
st.markdown(f"""
<div class="app-header">
    {logo_html}
    <div class="app-header-text">
        <h1>Datasheet Generator</h1>
        <p>Professional datasheet creation tool for power supply products</p>
    </div>
    <div class="app-header-spacer"></div>
</div>
""", unsafe_allow_html=True)

# Debug mode toggle (stored in session state)
if 'debug_mode' not in st.session_state:
    st.session_state.debug_mode = False

with st.expander("⚙️ Settings"):
    st.session_state.debug_mode = st.checkbox("Enable Debug Mode", value=st.session_state.debug_mode, 
                                                help="Show detailed processing information")

# --- CORE AI MULTIMODAL PROMPT ---
MULTIMODAL_SYSTEM_PROMPT = """
You are an expert engineering assistant with vision capabilities. Your task is to create a complete, professional datasheet for a new product model. You will receive the full text and ALL images from a source PDF, in the order they appear.

**YOUR MULTIMODAL TASK (NON-NEGOTIABLE):**

1.  **START WITH PRODUCT DESCRIPTION (CRITICAL):** Your output MUST begin IMMEDIATELY with a 2-4 sentence product description paragraph. DO NOT include:
    - Any title like "# [MODEL NAME]" or "## [MODEL NAME]"
    - Any standalone lines like as in the provided pdf but matching with the current output model name.
    - Any "## DESCRIPTION" header
    
    The description should describe what the product is, its key features, typical applications, and main benefits. Look at the source text carefully - there's usually an introductory paragraph before any sections. Adapt it for the target model.
    
    CORRECT output format:
    ```
    Advanced Energy's Artesyn LCM700 series provide for a very wide range of AC-DC embedded power requirement. Featuring high build quality with robust screw terminals, long life, and typical full-load efficiency of greater than 91 percent, these units are ideal for use in industrial and medical applications. They are backed by a comprehensive set of industrial and medical safety approvals and certificates.

    ## SPECIAL FEATURES
    
    - 720 W output power (840 W at 45°C for 24 V and 36 V models)
    - Low cost
    - 1.61" x 4.0" x 10.0"
    ...
    ```
    
    WRONG - DO NOT DO THIS:
    ```
    # ARTESYN LCM700
    900 Watts Bulk Front End
    Total Power: 900 W
    
    [description paragraph]
    ```

2.  **ANALYZE ALL INPUTS:** Read the source text AND visually analyze every image provided to understand its content and purpose (e.g., product photo, mechanical drawing, pinout diagram, chart).

3.  **PRESERVE IMAGE PLACEHOLDERS:** The source text contains [IMAGE_PLACEHOLDER: predicted_image_N.png] markers at the EXACT positions where images appear in the original PDF. You MUST keep these placeholders in the same relative positions in your output. Convert them to the format: [IMAGE: predicted_image_N.png, caption: "Your descriptive caption"]

4.  **DO NOT MOVE OR REORDER IMAGES:** Keep each image placeholder in the same position relative to the surrounding text. If a placeholder appears after "Electrical Specifications", keep it there in your output.

5.  **REPLICATE ALL SECTIONS AND LAYOUT WITH PROPER MARKDOWN FORMATTING:**
   - Use ## for major section headings (e.g., ## SPECIAL FEATURES, ## ELECTRICAL SPECIFICATIONS, ## MECHANICAL SPECIFICATIONS)
   - Use ### for subsection headings (e.g., ### Input Specifications, ### Output Specifications)
   - All specifications MUST be formatted as clean, properly-structured GitHub-flavored markdown tables
   - Table format example:

   | Parameter | Min | Typ | Max | Units |
|-----------|-----|-----|-----|-------|
| Input Voltage | 90 | 115 | 264 | VAC |
| Output Power | - | 300 | - | W |

   - Ensure all table columns are properly aligned with | separators
   - Include table header separator row with dashes (|---|---|)
   - Use bullet points with - for feature lists

6.  **SCALE DATA:** Logically scale all numerical specifications from the source text for the target model. Higher power models must have larger dimensions, weight, and appropriately scaled electrical values.

7.  **MAINTAIN SECTION ORDER:** Include ALL sections from the source PDF in the same order: Description (no header), then Features, then Specifications (Electrical, Mechanical, Environmental), Diagrams, etc.

8.  **GENERATE GRAPH DATA:** If the source text or images imply an efficiency graph, include a `[GRAPH_DATA: {"115V": [[load%, efficiency%], ...], "230V": [[load%, efficiency%], ...]}]` placeholder with scaled data points.

Your final output MUST be structured as:
1. Product description paragraph (NO header - just start with the text)
2. ## SPECIAL FEATURES (or similar section from source)
3. ## ELECTRICAL SPECIFICATIONS
4. ## MECHANICAL SPECIFICATIONS
5. Other sections...

CRITICAL REQUIREMENTS:
- ALWAYS start with a description paragraph (no ## header before it)
- Pay special attention to extracting tabular data from the source text and formatting it as proper markdown tables
- Keep image placeholders in their original positions
"""

# --- UTILITY AND HELPER FUNCTIONS ---

def extract_text_and_images_PAGE_AWARE(uploaded_file, min_dims=(150, 150), min_kb=15):
    """
    🎯 PAGE-AWARE EXTRACTION: Extracts images with their EXACT source page numbers!
    This ensures images are placed back on the same pages they came from.
    
    Returns: (text_with_placeholders, extracted_images)
    Each image will have 'source_page' attribute
    """
    import fitz  # PyMuPDF
    
    min_width, min_height = min_dims
    uploaded_file.seek(0)
    pdf_bytes = uploaded_file.read()
    
    try:
        # Open PDF with PyMuPDF to get page-by-page images
        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        pages_text = []
        extracted_images = []
        image_count = 0
        
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            
            # Extract text from this page
            page_text = page.get_text()
            pages_text.append(page_text)
            
            # Extract images from THIS PAGE ONLY
            image_list = page.get_images()
            
            for img_index, img in enumerate(image_list):
                xref = img[0]
                
                try:
                    # Get image bytes
                    base_image = pdf_document.extract_image(xref)
                    image_data = base_image["image"]
                    
                    # Check size
                    image_size_kb = len(image_data) / 1024
                    if image_size_kb < min_kb:
                        continue
                    
                    # Check dimensions
                    pil_image = Image.open(io.BytesIO(image_data))
                    if pil_image.width < min_width or pil_image.height < min_height:
                        continue
                    
                    # ✅ SUCCESS: Store image WITH its source page number!
                    image_count += 1
                    extracted_images.append({
                        'filename': f"predicted_image_{image_count}.png",
                        'data': image_data,
                        'format': (pil_image.format or 'png').lower(),
                        'source_page': page_num + 1,  # 1-indexed 🎯
                        'width': pil_image.width,
                        'height': pil_image.height
                    })
                    
                except Exception as e:
                    # Skip problematic images
                    continue
        
        pdf_document.close()
        
        # Now build text with placeholders AT THE CORRECT PAGES
        text_with_placeholders = ""
        
        for page_num in range(len(pages_text)):
            page_text = pages_text[page_num]
            
            # Add page text
            text_with_placeholders += page_text
            
            # Insert images that belong to THIS PAGE
            page_images = [img for img in extracted_images if img.get('source_page') == page_num + 1]
            
            if page_images:
                text_with_placeholders += "\n\n"
                for img in page_images:
                    text_with_placeholders += f"[IMAGE_PLACEHOLDER: {img['filename']}]\n\n"
            
            # Page break (except for last page)
            if page_num < len(pages_text) - 1:
                text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
        
        st.success(f"✅ PAGE-AWARE extraction: {len(extracted_images)} images from {len(pages_text)} pages")
        return text_with_placeholders, extracted_images
        
    except Exception as e:
        st.error(f"❌ PAGE-AWARE extraction failed: {e}")
        # Fallback to old method
        return extract_text_and_images_with_positions_OLD(uploaded_file, min_dims, min_kb)

def extract_text_and_images_HYBRID(uploaded_file, min_dims=(150, 150), min_kb=15):
    """
    🔥 HYBRID METHOD: 
    - Uses OLD reliable pdf2docx extraction (better image quality)
    - Adds PAGE TRACKING using PyMuPDF (accurate positioning)
    
    Best of both worlds!
    """
    import fitz  # PyMuPDF for page tracking
    min_width, min_height = min_dims
    
    uploaded_file.seek(0)
    pdf_bytes = uploaded_file.read()
    
    # Step 1: Get page-by-page image information using PyMuPDF (for tracking)
    page_image_map = {}  # Maps image hash -> page number
    try:
        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            image_list = page.get_images()
            
            for img in image_list:
                xref = img[0]
                try:
                    base_image = pdf_document.extract_image(xref)
                    image_data = base_image["image"]
                    
                    # Create hash of first 1000 bytes for matching
                    img_hash = hash(image_data[:min(1000, len(image_data))])
                    page_image_map[img_hash] = page_num + 1  # 1-indexed
                except:
                    continue
        
        pdf_document.close()
    except Exception as e:
        st.warning(f"⚠️ Page tracking failed, will use old method: {e}")
        return extract_text_and_images_with_positions_OLD(uploaded_file, min_dims, min_kb)
    
    # Step 2: Extract text using PyPDF2 (original method that works)
    uploaded_file.seek(0)
    try:
        pdf_reader = PyPDF2.PdfReader(uploaded_file)
        pages_text = []
        for page in pdf_reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages_text.append(page_text)
    except Exception as e:
        st.error(f"Failed to extract text: {e}")
        return "", []
    
    # Step 3: Extract images using pdf2docx (original method - better quality!)
    extracted_images = []
    with tempfile.TemporaryDirectory() as temp_dir:
        pdf_path = os.path.join(temp_dir, "temp.pdf")
        uploaded_file.seek(0)
        pdf_bytes = uploaded_file.read()
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        
        docx_path = os.path.join(temp_dir, "temp.docx")
        try:
            cv = Converter(pdf_path)
            cv.convert(docx_path)
            cv.close()
            
            if not os.path.exists(docx_path):
                st.error(f"❌ DOCX file was NOT created")
                return "\n".join(pages_text), []
            
            doc = Document(docx_path)
            saved_image_count = 0
            
            for rel in doc.part._rels.values():
                if "image" in rel.target_ref:
                    image_data = rel.target_part.blob
                    image_size_kb = len(image_data) / 1024
                    
                    # Filter by size
                    if image_size_kb < min_kb:
                        continue
                    
                    try:
                        image = Image.open(BytesIO(image_data))
                        
                        # Filter by dimensions
                        if image.width < min_width or image.height < min_height:
                            continue
                        
                        saved_image_count += 1
                        
                        # 🔥 MATCH with page number using hash!
                        img_hash = hash(image_data[:min(1000, len(image_data))])
                        source_page = page_image_map.get(img_hash, None)
                        
                        # If no match, estimate based on order
                        if source_page is None:
                            source_page = min(len(pages_text), max(1, (saved_image_count * len(pages_text)) // max(1, len(doc.part._rels))))
                        
                        extracted_images.append({
                            'filename': f"predicted_image_{saved_image_count}.png",
                            'data': image_data,
                            'format': (image.format or 'png').lower(),
                            'source_page': source_page,  # 🎯 PAGE TRACKING!
                            'width': image.width,
                            'height': image.height
                        })
                    except Exception as img_error:
                        continue
                        
        except Exception as e:
            st.error(f"⚠️ Could not extract images: {e}")
    
    # Step 4: Build text with placeholders AT THE CORRECT PAGES (NEW positioning logic!)
    text_with_placeholders = ""
    
    for page_num in range(len(pages_text)):
        page_text = pages_text[page_num]
        
        # Add page text
        text_with_placeholders += page_text
        
        # Insert images that belong to THIS PAGE
        page_images = [img for img in extracted_images if img.get('source_page') == page_num + 1]
        
        if page_images:
            text_with_placeholders += "\n\n"
            for img in page_images:
                text_with_placeholders += f"[IMAGE_PLACEHOLDER: {img['filename']}]\n\n"
        
        # Page break (except for last page)
        if page_num < len(pages_text) - 1:
            text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
    
    st.success(f"✅ HYBRID extraction: {len(extracted_images)} images from {len(pages_text)} pages (pdf2docx + page tracking)")
    return text_with_placeholders, extracted_images


def extract_text_and_images_with_AI_ANALYSIS(uploaded_file, min_dims=(150, 150), min_kb=15):
    """
    🧠 AI-POWERED METHOD: 
    1. Extract text and images using pdf2docx (reliable)
    2. Generate PDF without images first
    3. Use OpenAI Vision to analyze original PDF + extracted images
    4. Place images under correct topics/sections
    
    Returns: (text_with_placeholders, extracted_images)
    """
    min_width, min_height = min_dims
    
    # Step 1: Extract text using PyPDF2 (original method that works)
    uploaded_file.seek(0)
    try:
        pdf_reader = PyPDF2.PdfReader(uploaded_file)
        pages_text = []
        for page in pdf_reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages_text.append(page_text)
    except Exception as e:
        st.error(f"Failed to extract text: {e}")
        return "", []
    
    # Step 2: Extract images using pdf2docx (original method - better quality!)
    extracted_images = []
    with tempfile.TemporaryDirectory() as temp_dir:
        pdf_path = os.path.join(temp_dir, "temp.pdf")
        uploaded_file.seek(0)
        pdf_bytes = uploaded_file.read()
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        
        docx_path = os.path.join(temp_dir, "temp.docx")
        try:
            cv = Converter(pdf_path)
            cv.convert(docx_path)
            cv.close()
            
            if not os.path.exists(docx_path):
                st.error(f"❌ DOCX file was NOT created")
                return "\n".join(pages_text), []
            
            doc = Document(docx_path)
            saved_image_count = 0
            
            for rel in doc.part._rels.values():
                if "image" in rel.target_ref:
                    image_data = rel.target_part.blob
                    image_size_kb = len(image_data) / 1024
                    
                    # Filter by size
                    if image_size_kb < min_kb:
                        continue
                    
                    try:
                        image = Image.open(BytesIO(image_data))
                        
                        # Filter by dimensions
                        if image.width < min_width or image.height < min_height:
                            continue
                        
                        saved_image_count += 1
                        
                        extracted_images.append({
                            'filename': f"predicted_image_{saved_image_count}.png",
                            'data': image_data,
                            'format': (image.format or 'png').lower(),
                            'width': image.width,
                            'height': image.height
                        })
                    except Exception as img_error:
                        continue
                        
        except Exception as e:
            st.error(f"⚠️ Could not extract images: {e}")
    
    if not extracted_images:
        st.warning("⚠️ No images extracted, using text-only mode")
        text_with_placeholders = "\n--- PAGE BREAK ---\n\n".join(pages_text)
        return text_with_placeholders, extracted_images
    
    # Step 3: Use OpenAI Vision to analyze original PDF and place images correctly
    st.info(f"🧠 AI Analysis: Analyzing {len(extracted_images)} images with Custom Model...")
    
    try:
        # Convert original PDF to images for analysis
        import fitz
        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        # Get first few pages for analysis (to understand structure)
        analysis_pages = min(3, len(pdf_document))
        page_images_base64 = []
        
        for page_num in range(analysis_pages):
            page = pdf_document[page_num]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            img_data = pix.tobytes("png")
            img_base64 = base64.b64encode(img_data).decode()
            page_images_base64.append(img_base64)
        
        pdf_document.close()
        
        # Prepare extracted images for analysis
        extracted_images_base64 = []
        for img in extracted_images:
            img_base64 = base64.b64encode(img['data']).decode()
            extracted_images_base64.append({
                'filename': img['filename'],
                'data': img_base64,
                'width': img['width'],
                'height': img['height']
            })
        
        # Call OpenAI Vision to analyze and place images
        image_placement = analyze_and_place_images_with_vision(
            pages_text, 
            page_images_base64, 
            extracted_images_base64
        )
        
        if image_placement:
            # Use AI-determined placement
            text_with_placeholders = build_text_with_ai_placed_images(pages_text, image_placement)
            st.success(f"✅ AI placed {len(extracted_images)} images in correct sections!")
        else:
            # Fallback to simple distribution
            st.warning("⚠️ AI analysis failed, using simple distribution")
            text_with_placeholders = build_text_with_simple_distribution(pages_text, extracted_images)
            
    except Exception as e:
        st.error(f"❌ AI analysis failed: {e}")
        st.warning("⚠️ Using simple distribution as fallback")
        text_with_placeholders = build_text_with_simple_distribution(pages_text, extracted_images)
    
    return text_with_placeholders, extracted_images


def analyze_and_place_images_with_vision(pages_text, page_images_base64, extracted_images_base64):
    """
    Use OpenAI Vision to analyze PDF pages and extracted images to determine correct placement.
    """
    try:
        # Prepare the prompt for OpenAI Vision
        vision_prompt = f"""
You are an expert at analyzing technical PDFs and placing images in the correct sections.

I have a PDF with {len(pages_text)} pages and {len(extracted_images_base64)} extracted images.

TASK: Analyze the PDF pages and extracted images, then determine where each image should be placed.

PDF PAGES TEXT:
{chr(10).join([f"=== PAGE {i+1} ===" + chr(10) + page for i, page in enumerate(pages_text[:3])])}

EXTRACTED IMAGES:
{chr(10).join([f"Image {i+1}: {img['filename']} ({img['width']}x{img['height']}px)" for i, img in enumerate(extracted_images_base64)])}

Please analyze the PDF pages and determine:
1. What topics/sections are on each page
2. What each extracted image shows
3. Which image belongs to which section/topic

Return your analysis as JSON in this format:
{{
    "sections": [
        {{"page": 1, "title": "Section Name", "content": "Brief description"}},
        {{"page": 2, "title": "Another Section", "content": "Brief description"}}
    ],
    "image_placements": [
        {{"image_filename": "predicted_image_1.png", "page": 1, "section": "Section Name", "reason": "Why this image belongs here"}},
        {{"image_filename": "predicted_image_2.png", "page": 2, "section": "Another Section", "reason": "Why this image belongs here"}}
    ]
}}
"""

        # Prepare images for OpenAI Vision
        vision_images = []
        
        # Add PDF pages
        for i, page_img in enumerate(page_images_base64):
            vision_images.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{page_img}",
                    "detail": "high"
                }
            })
        
        # Add extracted images
        for img in extracted_images_base64:
            vision_images.append({
                "type": "image_url", 
                "image_url": {
                    "url": f"data:image/png;base64,{img['data']}",
                    "detail": "high"
                }
            })
        
        # Call OpenAI Vision
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": vision_prompt}
                    ] + vision_images
                }
            ],
            max_tokens=2000,
            temperature=0.1
        )
        
        # Parse JSON response
        import json
        result = json.loads(response.choices[0].message.content)
        return result
        
    except Exception as e:
        st.error(f"❌ OpenAI Vision analysis failed: {e}")
        return None


def build_text_with_ai_placed_images(pages_text, image_placement):
    """
    Build text with images placed according to AI analysis.
    """
    text_with_placeholders = ""
    
    for page_num, page_text in enumerate(pages_text):
        # Add page text
        text_with_placeholders += page_text
        
        # Find images that belong to this page
        page_images = [img for img in image_placement.get('image_placements', []) if img['page'] == page_num + 1]
        
        if page_images:
            text_with_placeholders += "\n\n"
            for img in page_images:
                text_with_placeholders += f"[IMAGE_PLACEHOLDER: {img['image_filename']}]\n"
                text_with_placeholders += f"<!-- AI placed in: {img['section']} - {img['reason']} -->\n\n"
        
        # Page break (except for last page)
        if page_num < len(pages_text) - 1:
            text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
    
    return text_with_placeholders


def build_text_with_simple_distribution(pages_text, extracted_images):
    """
    Fallback: Simple even distribution of images across pages.
    """
    text_with_placeholders = ""
    total_images = len(extracted_images)
    total_pages = len(pages_text)
    
    if total_images == 0:
        return "\n--- PAGE BREAK ---\n\n".join(pages_text)
    
    images_per_page = max(1, total_images // total_pages)
    extra_images = total_images % total_pages
    
    image_index = 0
    
    for page_num, page_text in enumerate(pages_text):
        page_image_count = images_per_page
        if page_num < extra_images:
            page_image_count += 1
        
        text_with_placeholders += page_text
        
        if page_image_count > 0 and image_index < total_images:
            text_with_placeholders += "\n\n"
            for _ in range(min(page_image_count, total_images - image_index)):
                if image_index < total_images:
                    image_filename = extracted_images[image_index]['filename']
                    text_with_placeholders += f"[IMAGE_PLACEHOLDER: {image_filename}]\n\n"
                    image_index += 1
        
        if page_num < total_pages - 1:
            text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
    
    return text_with_placeholders


def extract_text_and_images_with_positions_OLD(uploaded_file, min_dims=(150, 150), min_kb=15):
    """
    OLD METHOD: Extract text and images, inserting placeholders in text at regular intervals.
    Falls back to reliable extraction methods.
    Returns: (text_with_placeholders, extracted_images)
    """
    min_width, min_height = min_dims
    
    # Extract text using PyPDF2 (original method that works)
    uploaded_file.seek(0)
    try:
        pdf_reader = PyPDF2.PdfReader(uploaded_file)
        pages_text = []
        for page in pdf_reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages_text.append(page_text)
    except Exception as e:
        st.error(f"Failed to extract text: {e}")
        return "", []
    
    # Extract images using pdf2docx (original method that works)
    extracted_images = []
    with tempfile.TemporaryDirectory() as temp_dir:
        pdf_path = os.path.join(temp_dir, "temp.pdf")
        uploaded_file.seek(0)
        pdf_bytes = uploaded_file.read()
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        
        if st.session_state.get('debug_mode', False):
            st.info(f"📄 DEBUG: PDF saved to temp path, size: {len(pdf_bytes)} bytes")
        
        docx_path = os.path.join(temp_dir, "temp.docx")
        try:
            if st.session_state.get('debug_mode', False):
                st.info(f"🔄 DEBUG: Starting PDF to DOCX conversion...")
            cv = Converter(pdf_path)
            cv.convert(docx_path)
            cv.close()
            if st.session_state.get('debug_mode', False):
                st.success(f"✅ DEBUG: DOCX conversion completed")
            
            # Check if DOCX file was created
            if not os.path.exists(docx_path):
                st.error(f"❌ DEBUG: DOCX file was NOT created at {docx_path}")
                return "\n".join(pages_text), []
            
            docx_size = os.path.getsize(docx_path)
            if st.session_state.get('debug_mode', False):
                st.info(f"📦 DEBUG: DOCX file created, size: {docx_size} bytes")
            
            doc = Document(docx_path)
            if st.session_state.get('debug_mode', False):
                st.info(f"📖 DEBUG: DOCX document opened successfully")
            
            saved_image_count = 0
            total_images_found = 0
            filtered_by_size = 0
            filtered_by_dimensions = 0
            
            for rel in doc.part._rels.values():
                if "image" in rel.target_ref:
                    total_images_found += 1
                    image_data = rel.target_part.blob
                    image_size_kb = len(image_data) / 1024
                    
                    if image_size_kb < min_kb:
                        filtered_by_size += 1
                        if st.session_state.get('debug_mode', False):
                            st.warning(f"⚠️ DEBUG: Image {total_images_found} filtered by size: {image_size_kb:.2f} KB < {min_kb} KB")
                        continue
                    try:
                        image = Image.open(BytesIO(image_data))
                        if image.width < min_width or image.height < min_height:
                            filtered_by_dimensions += 1
                            if st.session_state.get('debug_mode', False):
                                st.warning(f"⚠️ DEBUG: Image {total_images_found} filtered by dimensions: {image.width}x{image.height} < {min_width}x{min_height}")
                            continue
                        saved_image_count += 1
                        if st.session_state.get('debug_mode', False):
                            st.success(f"✅ DEBUG: Image {saved_image_count} accepted: {image.width}x{image.height}, {image_size_kb:.2f} KB")
                        extracted_images.append({
                            'filename': f"predicted_image_{saved_image_count}.png",
                            'data': image_data,
                            'format': (image.format or 'png').lower()
                        })
                    except Exception as img_error:
                        if st.session_state.get('debug_mode', False):
                            st.warning(f"⚠️ DEBUG: Image {total_images_found} failed to open: {img_error}")
                        continue
            
            if st.session_state.get('debug_mode', False):
                st.info(f"📊 DEBUG: Total images found in DOCX: {total_images_found}, Filtered by size: {filtered_by_size}, Filtered by dimensions: {filtered_by_dimensions}, Accepted: {saved_image_count}")
        except Exception as e:
            st.error(f"⚠️ DETAILED ERROR - Could not extract images: {type(e).__name__}: {str(e)}")
            st.code(traceback.format_exc())
            # Don't return empty - continue with text extraction
            # return "", [], []
    
    # IMPROVED: Distribute images evenly across pages WITHIN content
    text_with_placeholders = ""
    total_images = len(extracted_images)
    total_pages = len(pages_text)
    
    if total_images == 0:
        # No images - just join pages with breaks
        for page_num, page_text in enumerate(pages_text):
            text_with_placeholders += page_text
            if page_num < total_pages - 1:
                text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
        return text_with_placeholders, extracted_images
    
    # Calculate how many images per page
    images_per_page = max(1, total_images // total_pages)
    extra_images = total_images % total_pages  # Distribute remainder
    
    # Debug info
    st.info(f"📊 Image Distribution: {total_images} images across {total_pages} pages")
    st.info(f"📊 Base: {images_per_page} images/page, Extra: {extra_images} pages get +1 image")
    
    image_index = 0
    
    for page_num, page_text in enumerate(pages_text):
        # Calculate how many images this page should get
        page_image_count = images_per_page
        if page_num < extra_images:  # Give extra images to first few pages
            page_image_count += 1
        
        # Split page text into lines for better placement
        lines = page_text.split('\n')
        text_with_placeholders += page_text
        
        # Add images for this page AFTER the page content
        if page_image_count > 0 and image_index < total_images:
            text_with_placeholders += "\n\n"
            
            for _ in range(min(page_image_count, total_images - image_index)):
                if image_index < total_images:
                    image_filename = extracted_images[image_index]['filename']
                    text_with_placeholders += f"[IMAGE_PLACEHOLDER: {image_filename}]\n\n"
                    image_index += 1
        
        # Page break (except for last page)
        if page_num < total_pages - 1:
            text_with_placeholders += "\n--- PAGE BREAK ---\n\n"
    
    return text_with_placeholders, extracted_images


# ==========================================
# ITERATIVE PAGE-BY-PAGE GENERATION SYSTEM
# Quality-gated pipeline with visual comparison
# ==========================================

def analyze_single_page_with_vision(page_screenshot, page_text, page_num):
    """
    Analyze a single PDF page with OpenAI Vision to extract:
    - All sections/headings
    - All images with their sizes, positions, and surrounding context
    - Page layout structure
    
    Returns: {
        'page_num': 1,
        'sections': [...],
        'images': [
            {
                'number': 1,
                'description': '...',
                'width_px': 500,
                'height_px': 300,
                'position': 'top/middle/bottom',
                'section': '...',
                'text_before': '...',
                'text_after': '...'
            }
        ]
    }
    """
    import base64
    
    base64_screenshot = base64.b64encode(page_screenshot).decode('utf-8')
    
    prompt = f"""Analyze this PDF page {page_num} from a technical datasheet.

**YOUR TASK:**
1. Identify ALL visual elements (images, diagrams, charts, photos)
2. For EACH image, measure its approximate size and position
3. Identify what text comes before and after each image
4. List all section headings visible

**Page Text (for reference):**
```
{page_text[:3000]}
```

**RESPOND IN THIS JSON FORMAT:**
{{
  "page_num": {page_num},
  "sections": ["SECTION 1", "SECTION 2", ...],
  "total_images": <count>,
  "images": [
    {{
      "number": 1,
      "description": "product photo showing front panel",
      "approximate_width_px": 500,
      "approximate_height_px": 300,
      "position_on_page": "top/middle/bottom",
      "section_it_belongs_to": "SPECIAL FEATURES",
      "text_immediately_before": "exact 10-15 words before image",
      "text_immediately_after": "exact 10-15 words after image",
      "is_large_image": true/false
    }}
  ]
}}

**BE THOROUGH** - Missing images will break the system!"""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_screenshot}",
                                "detail": "high"
                            }
                        }
                    ]
                }
            ],
            max_tokens=2000,
            temperature=0.1
        )
        
        response_text = response.choices[0].message.content
        
        # Parse JSON
        if "```json" in response_text:
            json_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            json_text = response_text.split("```")[1].split("```")[0].strip()
        else:
            json_text = response_text.strip()
        
        result = json.loads(json_text)
        return result
        
    except Exception as e:
        st.error(f"❌ Page {page_num} analysis failed: {e}")
        return {'page_num': page_num, 'sections': [], 'total_images': 0, 'images': []}

def compare_pages_with_vision(source_page_img, generated_page_img, page_num):
    """
    Compare source page with generated page using Vision API.
    Returns similarity score (0-100) and feedback on differences.
    """
    import base64
    
    source_b64 = base64.b64encode(source_page_img).decode('utf-8')
    generated_b64 = base64.b64encode(generated_page_img).decode('utf-8')
    
    prompt = f"""Compare these two datasheet pages (Page {page_num}):
- Image 1: SOURCE (original)
- Image 2: GENERATED (our output)

**Evaluate:**
1. **Layout Match**: Are sections in the same positions? (0-30 points)
2. **Image Placement**: Are images in the same locations? (0-30 points)
3. **Content Accuracy**: Is text content similar? (0-20 points)
4. **Visual Fidelity**: Does it look professional? (0-20 points)

**Respond in JSON:**
{{
  "similarity_score": <0-100>,
  "layout_match": <0-30>,
  "image_placement": <0-30>,
  "content_accuracy": <0-20>,
  "visual_fidelity": <0-20>,
  "differences": [
    "Image 1 is missing in generated",
    "Section header placement is off",
    ...
  ],
  "suggestions": [
    "Move image 1 after 'Special Features' heading",
    "Adjust spacing between sections",
    ...
  ]
}}"""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "text", "text": "SOURCE PAGE:"},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{source_b64}",
                                "detail": "high"
                            }
                        },
                        {"type": "text", "text": "GENERATED PAGE:"},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{generated_b64}",
                                "detail": "high"
                            }
                        }
                    ]
                }
            ],
            max_tokens=1500,
            temperature=0.1
        )
        
        response_text = response.choices[0].message.content
        
        # Parse JSON
        if "```json" in response_text:
            json_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            json_text = response_text.split("```")[1].split("```")[0].strip()
        else:
            json_text = response_text.strip()
        
        result = json.loads(json_text)
        return result
        
    except Exception as e:
        st.warning(f"⚠️ Page {page_num} comparison failed: {e}")
        return {
            'similarity_score': 50,
            'differences': [f"Comparison failed: {str(e)}"],
            'suggestions': ["Manual review needed"]
        }

def generate_content_for_single_page(page_data, analysis, target_model_name, all_images, previous_feedback=None):
    """
    Generate markdown content for a SINGLE PAGE using Gemini Pro.
    
    Args:
        page_data: Dict with 'text', 'page_num', 'screenshot'
        analysis: Vision analysis result from analyze_single_page_with_vision
        target_model_name: Target product name (e.g., "LCM900")
        all_images: List of all extracted images
        previous_feedback: Optional feedback from previous attempt (for retry)
    
    Returns:
        Markdown string for this page only
    """
    try:
        page_num = page_data['page_num']
        page_text = page_data['text']
        sections = analysis.get('sections', [])
        detected_images = analysis.get('images', [])
        
        # Build feedback context if retrying
        feedback_context = ""
        if previous_feedback:
            feedback_context = f"""
**RETRY FEEDBACK FROM PREVIOUS ATTEMPT:**
Similarity Score: {previous_feedback.get('similarity_score', 'N/A')}%
Issues Found:
{chr(10).join(['- ' + d for d in previous_feedback.get('differences', [])])}

Improvement Suggestions:
{chr(10).join(['- ' + s for s in previous_feedback.get('suggestions', [])])}

**You MUST address these issues in this retry!**
"""
        
        # Match detected images to actual extracted images for THIS PAGE
        # We now receive only the images for this specific page (all_images = page_images)
        image_placeholders = []
        
        for i, detected_img in enumerate(detected_images):
            if i < len(all_images):
                actual_img = all_images[i]
                image_placeholders.append({
                    'filename': actual_img['filename'],
                    'position': detected_img.get('position', 'unknown'),
                    'section': detected_img.get('section', 'unknown'),
                    'text_before': detected_img.get('text_before', '')[:50],
                    'text_after': detected_img.get('text_after', '')[:50]
                })
            else:
                # No more images available for this page
                break
        
        # Build image instructions
        image_instructions = ""
        if image_placeholders:
            image_instructions = "**AVAILABLE IMAGES TO PLACE:**\n"
            for i, img_info in enumerate(image_placeholders):
                image_instructions += f"{i+1}. {img_info['filename']} - Position: {img_info['position']}, Section: {img_info['section']}\n"
            image_instructions += "\n**You MUST place these images using this EXACT format:**\n"
            image_instructions += "[IMAGE: filename.png, caption: \"Description of the image\"]\n"
            image_instructions += "\nPlace each image at the EXACT position where it appears in the source page!\n"
        
        # Prepare the prompt for Gemini
        gemini_prompt = f"""You are an expert technical documentation specialist creating a datasheet for {target_model_name}.

**TASK:** Generate markdown content for PAGE {page_num} ONLY.

**SOURCE PAGE TEXT:**
```
{page_text}
```

**DETECTED STRUCTURE (from Vision AI):**
- Sections on this page: {', '.join(sections) if sections else 'Unknown'}
- Number of images: {len(detected_images)}

{image_instructions}

**IMAGE CONTEXT (where each image should be placed):**
{chr(10).join([f"Image {i+1} ({img_info['filename']}): Context Before='{img_info['text_before']}...', Context After='{img_info['text_after']}...'" for i, img_info in enumerate(image_placeholders)]) if image_placeholders else 'No images on this page'}

{feedback_context}

**CRITICAL RULES:**
1. Generate content for PAGE {page_num} ONLY - don't include content from other pages
2. Use EXACT section names detected: {', '.join(sections) if sections else 'match source'}
3. Place image placeholders [IMAGE: filename, caption: "..."] at EXACT positions where they appear in source
4. Extract EXACT specifications from source - don't invent values
5. Maintain EXACT layout structure from source page
6. Use proper markdown tables (| column | column |) if tables exist
7. Replace source model name with {target_model_name} consistently
8. **CRITICAL**: Include ALL {len(image_placeholders)} image placeholders with their EXACT filenames shown above!

**OUTPUT FORMAT:**
Generate ONLY the markdown content for page {page_num}. Start directly with section headers or content, no preamble.
Make sure to include image placeholders [IMAGE: filename, caption: "..."] at the correct positions!
"""
        
        # Call Gemini Pro
        response = gemini_model.generate_content(
            gemini_prompt,
            generation_config={
                'temperature': 0.2,
                'top_p': 0.95,
                'top_k': 40,
                'max_output_tokens': 4096,
            }
        )
        
        return response.text
        
    except Exception as e:
        st.error(f"❌ Single-page generation failed for page {page_num}: {e}")
        import traceback
        st.code(traceback.format_exc())
        return None

def build_single_page_pdf(markdown_content, page_images, page_num, target_model_name):
    """
    Build a single-page PDF from markdown content for visual comparison.
    
    Args:
        markdown_content: Markdown string for this page
        page_images: List of images for this page
        page_num: Page number (1-indexed)
        target_model_name: Product name
    
    Returns:
        PIL Image of the generated page
    """
    try:
        import fitz  # PyMuPDF
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.units import inch
        
        # Create a simple PDF with the content (minimal styling for now)
        pdf_buffer = io.BytesIO()
        c = canvas.Canvas(pdf_buffer, pagesize=letter)
        width, height = letter
        
        # Draw simple text content (simplified version)
        c.setFont("Helvetica", 10)
        y = height - inch  # Start from top
        
        # Add page number for reference
        c.drawString(inch, y, f"Page {page_num} - {target_model_name}")
        y -= 20
        
        # Draw markdown content (simplified - just text lines)
        for line in markdown_content.split('\n')[:30]:  # Limit lines
            if y < inch:  # Don't go below bottom margin
                break
            c.drawString(inch, y, line[:80])  # Limit line length
            y -= 15
        
        c.save()
        
        # Convert PDF to image using PyMuPDF
        pdf_buffer.seek(0)
        pdf_doc = fitz.open(stream=pdf_buffer.read(), filetype="pdf")
        page = pdf_doc[0]
        
        # Render to image
        zoom = 2  # 144 DPI
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        
        # Convert to PIL Image
        img_data = pix.tobytes("png")
        pil_image = Image.open(io.BytesIO(img_data))
        
        pdf_doc.close()
        
        return pil_image
        
    except Exception as e:
        st.error(f"❌ Single-page PDF build failed: {e}")
        import traceback
        st.code(traceback.format_exc())
        return None

def generate_pdf_with_iterative_quality_check(
    uploaded_file,
    target_model_name,
    min_dims=(150, 150),
    min_kb=15,
    quality_threshold=90,
    max_retries=3
):
    """
    ITERATIVE PAGE-BY-PAGE PDF GENERATION WITH QUALITY GATES
    
    Your brilliant approach:
    1. Analyze page N with Vision
    2. Extract images for page N
    3. Generate content for page N
    4. Build page N
    5. Compare source vs generated
    6. If similarity < 90%, retry with feedback
    7. Move to next page only when current page passes
    
    Returns: Complete PDF built page-by-page with quality verification
    """
    
    st.info("🎯 Starting ITERATIVE PAGE-BY-PAGE generation with quality gates...")
    
    # Step 1: Extract all pages with screenshots using PyMuPDF (no poppler needed!)
    try:
        import fitz  # PyMuPDF
        
        uploaded_file.seek(0)
        pdf_bytes = uploaded_file.read()
        
        # Open PDF with PyMuPDF
        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        pages_data = []
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            
            # Render page to image (PNG)
            zoom = 2  # Increase for better quality (2 = 144 DPI)
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            
            # Convert pixmap to PIL Image
            img_data = pix.tobytes("png")
            screenshot_pil = Image.open(io.BytesIO(img_data))
            
            # Get screenshot as bytes
            img_byte_arr = io.BytesIO()
            screenshot_pil.save(img_byte_arr, format='PNG')
            screenshot_bytes = img_byte_arr.getvalue()
            
            # Extract text
            page_text = page.get_text()
            
            pages_data.append({
                'page_num': page_num + 1,  # 1-indexed for display
                'text': page_text,
                'screenshot': screenshot_bytes,
                'screenshot_pil': screenshot_pil
            })
        
        pdf_document.close()
        st.success(f"✅ Extracted {len(pages_data)} pages with screenshots (using PyMuPDF)")
    
    except Exception as e:
        st.error(f"❌ Failed to extract pages: {e}")
        import traceback
        st.code(traceback.format_exc())
        return None
    
    # Step 2: Extract ALL images from PDF (we'll match them to pages later)
    all_extracted_images = []
    with tempfile.TemporaryDirectory() as temp_dir:
        pdf_path = os.path.join(temp_dir, "temp.pdf")
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)
        
        docx_path = os.path.join(temp_dir, "temp.docx")
        try:
            cv = Converter(pdf_path)
            cv.convert(docx_path)
            cv.close()
            
            doc = Document(docx_path)
            img_count = 0
            
            for rel in doc.part._rels.values():
                if "image" in rel.target_ref:
                    image_data = rel.target_part.blob
                    image_size_kb = len(image_data) / 1024
                    
                    if image_size_kb < min_kb:
                        continue
                    
                    try:
                        image = Image.open(BytesIO(image_data))
                        min_width, min_height = min_dims
                        if image.width < min_width or image.height < min_height:
                            continue
                        
                        img_count += 1
                        all_extracted_images.append({
                            'filename': f"predicted_image_{img_count}.png",
                            'data': image_data,
                            'width': image.width,
                            'height': image.height
                        })
                    except:
                        continue
            
            st.info(f"📦 Extracted {len(all_extracted_images)} images total")
        
        except Exception as e:
            st.warning(f"⚠️ Image extraction: {e}")
    
    # Step 3: Process each page iteratively with QUALITY GATES
    page_results = []
    all_generated_content = []  # Store markdown for each page
    
    # If no target model name, only do analysis (skip generation)
    if target_model_name is None:
        st.info("📋 Analysis-only mode: Extracting structure from all pages...")
        
        for page_data in pages_data:
            page_num = page_data['page_num']
            
            st.markdown(f"### 📄 Processing Page {page_num}")
            st.write(f"**Attempt 1/{max_retries}**")
            
            # Only analyze, don't generate
            with st.spinner(f"🔍 Analyzing page {page_num} structure..."):
                analysis = analyze_single_page_with_vision(
                    page_data['screenshot'],
                    page_data['text'],
                    page_num
                )
            
            num_images = analysis.get('total_images', 0)
            sections = analysis.get('sections', [])
            
            st.write(f"✅ Detected: {num_images} images, {len(sections)} sections")
            
            if num_images > 0:
                st.write(f"   Sections: {', '.join(sections[:3])}{' ...' if len(sections) > 3 else ''}")
            
            page_results.append({
                'page_num': page_num,
                'analysis': analysis,
                'content': None,  # No content generated yet
                'attempts': 1,
                'final_score': 0,
                'comparison': None
            })
            
            st.success(f"✅ Page {page_num} completed")
        
        # Return early without generation
        return {
            'pages_data': pages_data,
            'page_results': page_results,
            'all_images': all_extracted_images,
            'final_markdown': None,  # No markdown yet
            'avg_quality_score': 0
        }
    
    # Full generation mode (with target_model_name)
    # Track which images have been assigned to pages
    global_image_index = 0  # Global counter for assigning images sequentially
    
    for page_data in pages_data:
        page_num = page_data['page_num']
        
        st.markdown(f"### 📄 Processing Page {page_num}")
        
        # QUALITY GATE: Try up to max_retries times
        best_score = 0
        best_content = None
        best_comparison = None
        previous_feedback = None
        
        for attempt in range(1, max_retries + 1):
            st.write(f"**Attempt {attempt}/{max_retries}**")
            
            # Step 3.1: Analyze page with Vision
            with st.spinner(f"🔍 Analyzing page {page_num} structure..."):
                analysis = analyze_single_page_with_vision(
                    page_data['screenshot'],
                    page_data['text'],
                    page_num
                )
            
            num_images = analysis.get('total_images', 0)
            sections = analysis.get('sections', [])
            
            st.write(f"✅ Detected: {num_images} images, {len(sections)} sections")
            
            if num_images > 0:
                st.write(f"   Sections: {', '.join(sections[:3])}{' ...' if len(sections) > 3 else ''}")
            
            # Step 3.2: Generate content for this page
            # Calculate which images to assign to this page
            num_images_this_page = analysis.get('total_images', 0)
            page_images = all_extracted_images[global_image_index:global_image_index + num_images_this_page]
            
            with st.spinner(f"✍️ Generating content for page {page_num}..."):
                page_content = generate_content_for_single_page(
                    page_data,
                    analysis,
                    target_model_name,
                    page_images,  # Pass only images for this page
                    previous_feedback=previous_feedback
                )
            
            if not page_content:
                st.error(f"❌ Content generation failed for page {page_num}")
                break
            
            # Step 3.3: Build single-page PDF
            with st.spinner(f"📄 Building page {page_num} PDF..."):
                generated_page_img = build_single_page_pdf(
                    page_content,
                    [],  # Images would be matched here
                    page_num,
                    target_model_name
                )
            
            if not generated_page_img:
                st.error(f"❌ PDF building failed for page {page_num}")
                break
            
            # Step 3.4: Compare source vs generated
            with st.spinner(f"🔍 Comparing page {page_num}..."):
                # Convert generated PIL image to bytes
                img_byte_arr = io.BytesIO()
                generated_page_img.save(img_byte_arr, format='PNG')
                generated_bytes = img_byte_arr.getvalue()
                
                comparison = compare_pages_with_vision(
                    page_data['screenshot'],
                    generated_bytes,
                    page_num
                )
            
            score = comparison.get('similarity_score', 0)
            st.write(f"📊 Similarity Score: {score}% (Threshold: {quality_threshold}%)")
            
            # Update best result
            if score > best_score:
                best_score = score
                best_content = page_content
                best_comparison = comparison
            
            # Step 3.5: Check if quality threshold met
            if score >= quality_threshold:
                st.success(f"✅ Quality threshold met! ({score}% ≥ {quality_threshold}%)")
                break
            else:
                st.warning(f"⚠️ Below threshold. Retry needed.")
                
                # Show differences for debugging
                if comparison.get('differences'):
                    with st.expander("🔍 Detected Issues"):
                        for diff in comparison['differences'][:3]:
                            st.write(f"- {diff}")
                
                # Prepare feedback for next attempt
                previous_feedback = comparison
                
                # If last attempt, warn user
                if attempt == max_retries:
                    st.warning(f"⚠️ Max retries reached. Using best result ({best_score}%)")
        
        # Store the best result for this page
        page_results.append({
            'page_num': page_num,
            'analysis': analysis,
            'content': best_content,
            'attempts': attempt,
            'final_score': best_score,
            'comparison': best_comparison
        })
        
        all_generated_content.append(best_content)
        
        # Update global image index for next page
        global_image_index += analysis.get('total_images', 0)
        
        st.success(f"✅ Page {page_num} completed (Final Score: {best_score}%)")
    
    # Combine all page content into final markdown
    final_markdown = '\n\n'.join(all_generated_content)
    
    # Show summary
    avg_score = sum(r['final_score'] for r in page_results) / len(page_results) if page_results else 0
    st.success(f"✅ All pages completed! Average Quality Score: {avg_score:.1f}%")
    
    # Store results in session state
    return {
        'pages_data': pages_data,
        'page_results': page_results,
        'all_images': all_extracted_images,
        'final_markdown': final_markdown,
        'avg_quality_score': avg_score
    }

def annotate_image(img_data, labels):
    if not labels:
        return img_data
    image = Image.open(BytesIO(img_data))
    draw = ImageDraw.Draw(image)
    w, h = image.size
    for label in labels:
        x = (label.get('x_pct', 0) / 100) * w
        y = (label.get('y_pct', 0) / 100) * h
        color = label.get('color', 'black')
        draw.text((x, y), label['text'], fill=color)
    bio = BytesIO()
    image.save(bio, format=image.format or 'PNG')
    return bio.getvalue()

def generate_efficiency_graph(graph_data, temp_dir):
    try:
        data_115v = graph_data.get("115V", []); data_230v = graph_data.get("230V", [])
        if not data_115v or not data_230v: return None
        plt.style.use('seaborn-v0_8-whitegrid'); fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot([p[0] for p in data_115v], [p[1] for p in data_115v], marker='o', label='115 VAC', linewidth=2, color='#0066B3')
        ax.plot([p[0] for p in data_230v], [p[1] for p in data_230v], marker='s', label='230 VAC', linewidth=2, color='#2C3E50')
        ax.set_title('Efficiency vs. Load', fontsize=12, fontweight='bold')
        ax.set_xlabel('Load (%)', fontsize=10)
        ax.set_ylabel('Efficiency (%)', fontsize=10)
        ax.legend(frameon=True, shadow=True)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        graph_path = os.path.join(temp_dir, "predicted_graph.png")
        fig.savefig(graph_path, dpi=300, bbox_inches='tight'); plt.close(fig)
        return "predicted_graph.png"
    except Exception as e:
        st.warning(f"Could not generate efficiency graph: {e}"); return None

def process_line_for_styles(line):
    # Convert markdown bold and italic to reportlab tags
    line = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line)
    line = re.sub(r'\*(.*?)\*', r'<i>\1</i>', line)
    # Custom color tags: [color:#hex]text[/color]
    line = re.sub(r'\[color:([#0-9a-fA-F]{3,6})\](.*?)\[/color\]', r'<font color="\1">\2</font>', line)
    return line

# --- ENHANCED LCM-300 STYLE PDF BUILDER ---
class LCMStylePDFBuilder(BaseDocTemplate):
    """
    PDF Builder that replicates the LCM-300 datasheet professional format with product image in header
    """
    def __init__(self, filename, **kwargs):
        super().__init__(filename, **kwargs)
        self.model_name = kwargs.get('model_name', 'Unknown Model')
        self.power_rating = kwargs.get('power_rating', '300')
        self.company_name = kwargs.get('company_name', 'Advanced Energy Industries, Inc.')
        self.product_series = kwargs.get('product_series', 'ARTESYN')
        self.extracted_images = kwargs.get('extracted_images', [])
        self.style_settings = kwargs.get('style_settings', {})
        self.edited_captions = kwargs.get('edited_captions', {})
        self.image_labels = kwargs.get('image_labels', {})
        self.excluded_images = kwargs.get('excluded_images', set())
        self.source_text = kwargs.get('source_text', '')  # Store source text for extracting compliance
        self.source_structure = kwargs.get('source_structure', {})  # Store detected source structure
        self.exact_structure = kwargs.get('exact_structure', None)  # Store exact positioning structure
        
        # Get selected image for header (product image)
        self.header_image_index = kwargs.get('header_image_index', 0)
        if self.extracted_images and self.header_image_index < len(self.extracted_images):
            self.product_image = self.extracted_images[self.header_image_index]['data']
        else:
            self.product_image = None
        
        # Define page margins - reduced to use more space
        self.top_margin = 0.4 * inch
        self.bottom_margin = 0.5 * inch
        self.left_margin = 0.75 * inch
        self.right_margin = 0.75 * inch
        
        # Store page size for width calculations
        self.page_width = self.pagesize[0]
        self.page_height = self.pagesize[1]
        
        # Calculate actual content width (page width minus margins)
        self.content_width = self.page_width - self.left_margin - self.right_margin
        
        # Create frames and templates
        self._setup_page_templates()
        self.styles = self._create_custom_styles()

    def _setup_page_templates(self):
        """Setup page templates with custom headers and footers"""
        # Check if we should use two-column layout (for both AT A GLANCE and DATA SHEET)
        # Prioritize detected structure, fall back to source text analysis
        if self.source_structure and 'two_column_page1' in self.source_structure:
            # Use two-column layout for both AT A GLANCE and DATA SHEET
            has_two_column = self.source_structure.get('two_column_page1', False)
        else:
            has_two_column = self.has_at_a_glance_section()
        
        if has_two_column:
            # First page template - TWO COLUMN LAYOUT for professional appearance
            # Used for both AT A GLANCE and DATA SHEET layouts
            # Left column for main content (62% width)
            left_col_width = self.content_width * 0.62
            # Right column for specs box (35% width)
            right_col_width = self.content_width * 0.35
            col_gap = 0.15 * inch
            
            frame_first_left = Frame(
                self.left_margin, 
                self.bottom_margin, 
                left_col_width,
                self.page_height - self.bottom_margin - 2.2*inch,  # Space for enhanced header
                id='first_page_left',
                topPadding=0,
                bottomPadding=0,
                leftPadding=0,
                rightPadding=0,
                showBoundary=0
            )
            
            frame_first_right = Frame(
                self.left_margin + left_col_width + col_gap,
                self.bottom_margin,
                right_col_width,
                self.page_height - self.bottom_margin - 2.2*inch,  # Match left column
                id='first_page_right',
                topPadding=0,
                bottomPadding=0,
                leftPadding=0,
                rightPadding=0,
                showBoundary=0
            )
            
            template_first = PageTemplate(
                id='FirstPage',
                frames=[frame_first_left, frame_first_right],  # Two-column layout
                onPage=self._first_page_header_footer
            )
        else:
            # First page template - SINGLE COLUMN LAYOUT (standard layout, no specs box)
            frame_first_single = Frame(
                self.left_margin,
                self.bottom_margin,
                self.content_width,  # Full width
                self.page_height - self.bottom_margin - 2.2*inch,  # Space for enhanced header
                id='first_page_single',
                topPadding=0,
                bottomPadding=0,
                leftPadding=0,
                rightPadding=0,
                showBoundary=0
            )
            
            template_first = PageTemplate(
                id='FirstPage',
                frames=[frame_first_single],  # Single-column layout
                onPage=self._first_page_header_footer
            )
        
        # Subsequent pages template - WITH TRANSPARENT HEADER, more space for alternating header and footer
        frame_normal = Frame(
            self.left_margin,
            self.bottom_margin + 0.4*inch,  # Space for footer with page number
            self.content_width,
            self.page_height - self.bottom_margin - 0.4*inch - 0.6*inch,  # More space for transparent header (top)
            id='normal_page',
            topPadding=0,
            bottomPadding=0,
            leftPadding=0,
            rightPadding=0,
            showBoundary=0
        )
        template_normal = PageTemplate(
            id='NormalPage',
            frames=[frame_normal],
            onPage=self._normal_page_header_footer
        )
        
        # Last page template - NO HEADER SPACE, full page usage
        frame_last = Frame(
            0,  # No left margin
            self.bottom_margin + 0.4*inch,  # Space for footer with page number
            self.page_width,  # Full page width
            self.page_height - self.bottom_margin - 0.4*inch,  # Full height minus footer
            id='last_page',
            topPadding=0,
            bottomPadding=0,
            leftPadding=0,
            rightPadding=0,
            showBoundary=0
        )
        template_last = PageTemplate(
            id='LastPage',
            frames=[frame_last],
            onPage=self._last_page_header_footer
        )
        
        self.addPageTemplates([template_first, template_normal, template_last])

    def _create_custom_styles(self):
        """Create custom paragraph styles with neoApp5 font sizes"""
        styles = getSampleStyleSheet()
        
        # Brand colors
        brand_blue = colors.HexColor("#0066B3")
        dark_gray = colors.HexColor("#2C3E50")
        light_bg = colors.HexColor("#F8F9FA")
        
        # Section headers - larger font, full width
        styles.add(ParagraphStyle(
            name='SectionHeader',
            fontName='Helvetica-Bold',
            fontSize=13,
            textColor=colors.white,
            backColor=brand_blue,
            spaceBefore=14,
            spaceAfter=10,
            leftIndent=8,
            rightIndent=8,
            leading=16,
            alignment=TA_LEFT
        ))
        
        # Subsection headers - professional style
        styles.add(ParagraphStyle(
            name='SubsectionHeader',
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=dark_gray,
            spaceBefore=10,
            spaceAfter=6,
            leftIndent=0,
            rightIndent=0,
            borderBottomWidth=0.5,
            borderBottomColor=brand_blue,
            leading=14,
            alignment=TA_LEFT
        ))
        
        # Body text - professional size and spacing
        styles.add(ParagraphStyle(
            name='CustomBody',
            fontName='Helvetica',
            fontSize=9.5,
            textColor=colors.black,
            leading=13,
            spaceAfter=6,
            spaceBefore=2,
            leftIndent=0,
            rightIndent=0,
            alignment=TA_LEFT  # Left align for cleaner look
        ))
        
        # Bullet points - professional formatting
        styles.add(ParagraphStyle(
            name='BulletPoint',
            fontName='Helvetica',
            fontSize=9.5,
            textColor=colors.black,
            leading=13,
            leftIndent=15,
            firstLineIndent=-10,
            spaceBefore=2,
            spaceAfter=2,
            alignment=TA_LEFT
        ))
        
        # "AT A GLANCE" box title style - matching LCM-300
        styles.add(ParagraphStyle(
            name='GlanceTitle',
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=colors.white,
            backColor=colors.HexColor("#5A6C7D"),
            alignment=TA_CENTER,
            spaceBefore=0,
            spaceAfter=0,
            leftIndent=10,
            rightIndent=10,
            leading=13
        ))
        
        # "AT A GLANCE" box content style - smaller font
        styles.add(ParagraphStyle(
            name='GlanceContent',
            fontName='Helvetica',
            fontSize=9.5,
            textColor=colors.black,
            leading=12,
            spaceBefore=0,
            spaceAfter=0,
            leftIndent=0,
            rightIndent=0,
            alignment=TA_LEFT
        ))
        
        # AT A GLANCE section header - exact format from PDFs
        styles.add(ParagraphStyle(
            name='AtAGlanceHeader',
            fontName='Helvetica-Bold',
            fontSize=12,
            textColor=dark_gray,
            spaceBefore=8,
            spaceAfter=6,
            leftIndent=0,
            rightIndent=0,
            leading=14,
            alignment=TA_LEFT
        ))
        
        # AT A GLANCE section content - exact format from PDFs
        styles.add(ParagraphStyle(
            name='AtAGlanceContent',
            fontName='Helvetica',
            fontSize=10,
            textColor=colors.black,
            leading=14,
            spaceAfter=8,
            spaceBefore=2,
            leftIndent=0,
            rightIndent=0,
            alignment=TA_LEFT
        ))
        
        # Compliance/Safety label style - smaller font
        styles.add(ParagraphStyle(
            name='ComplianceLabel',
            fontName='Helvetica-Bold',
            fontSize=9.5,
            textColor=colors.black,
            leading=12,
            spaceBefore=1,
            spaceAfter=1,
            alignment=TA_LEFT
        ))
        
        # Table cell style - professional
        styles.add(ParagraphStyle(
            name='TableCell',
            fontName='Helvetica',
            fontSize=9,
            leading=11,
            textColor=colors.black,
            leftIndent=0,
            rightIndent=0,
            alignment=TA_CENTER
        ))
        
        # Table header style
        styles.add(ParagraphStyle(
            name='TableHeader',
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=12,
            textColor=colors.white,
            leftIndent=0,
            rightIndent=0,
            alignment=TA_CENTER
        ))
        
        # Caption style
        styles.add(ParagraphStyle(
            name='Caption',
            fontName='Helvetica-Oblique',
            fontSize=9,
            textColor=colors.HexColor("#666666"),
            alignment=TA_CENTER,
            spaceAfter=12
        ))
        
        # Footer style
        styles.add(ParagraphStyle(
            name='Footer',
            fontName='Helvetica',
            fontSize=8,
            textColor=colors.HexColor("#999999"),
            alignment=TA_CENTER
        ))
        
        return styles

    def _first_page_header_footer(self, canvas, doc):
        """Draw professional header matching Advanced Energy PDF structure exactly"""
        canvas.saveState()
        
        # Draw header background with subtle color
        header_height = 2.0*inch
        canvas.setFillColor(colors.HexColor("#F5F7FA"))
        canvas.rect(0, self.page_height - header_height, 
                   self.page_width, header_height, fill=1, stroke=0)
        
        # Add blue accent bar at the very top
        canvas.setFillColor(colors.HexColor("#0066B3"))
        canvas.rect(0, self.page_height - 0.15*inch, 
                   self.page_width, 0.15*inch, fill=1, stroke=0)
        
        # Company branding (top left) - exact format from PDFs
        canvas.setFont('Helvetica-Bold', 11)
        canvas.setFillColor(colors.HexColor("#0066B3"))
        canvas.drawString(self.left_margin, 
                         self.page_height - 0.5*inch,
                         self.product_series)
        
        # Model name (hero title - left side) - large and bold
        canvas.setFont('Helvetica-Bold', 36)
        canvas.setFillColor(colors.HexColor("#2C3E50"))
        canvas.drawString(self.left_margin,
                         self.page_height - 0.95*inch,
                         self.model_name)
        
        # Power rating subtitle (left side) - clean and readable
        canvas.setFont('Helvetica', 16)
        canvas.setFillColor(colors.HexColor("#5A6C7D"))
        canvas.drawString(self.left_margin,
                         self.page_height - 1.25*inch,
                         f"{self.power_rating} Watts Bulk Front End")
        
        # Product images (right side of header) - enhanced
        if self.product_image:
            try:
                # Main product image - larger and prominent
                img = RLImage(io.BytesIO(self.product_image), 
                            width=2.2*inch, height=1.6*inch, kind='proportional')
                img.drawOn(canvas, 
                          self.page_width - self.right_margin - 2.3*inch, 
                          self.page_height - 1.85*inch)
                
            except Exception as e:
                st.warning(f"⚠️ Could not render product image in header: {e}")
                # Draw a placeholder rectangle if image fails
                canvas.setFillColor(colors.HexColor("#F0F0F0"))
                canvas.rect(self.page_width - self.right_margin - 2.3*inch, 
                           self.page_height - 1.85*inch,
                           2.2*inch, 1.6*inch, fill=1, stroke=0)
                
                # Add placeholder text
                canvas.setFont('Helvetica', 10)
                canvas.setFillColor(colors.HexColor("#999999"))
                canvas.drawCentredString(
                    self.page_width - self.right_margin - 1.2*inch,
                    self.page_height - 1.5*inch,
                    "Product Image"
                )
        else:
            st.warning("⚠️ No product image available for header")
            # Draw a placeholder rectangle when no image
            canvas.setFillColor(colors.HexColor("#F0F0F0"))
            canvas.rect(self.page_width - self.right_margin - 2.3*inch, 
                       self.page_height - 1.85*inch,
                       2.2*inch, 1.6*inch, fill=1, stroke=0)
            
            # Add placeholder text
            canvas.setFont('Helvetica', 10)
            canvas.setFillColor(colors.HexColor("#999999"))
            canvas.drawCentredString(
                self.page_width - self.right_margin - 1.2*inch,
                self.page_height - 1.5*inch,
                "No Image Available"
            )
        
        # Footer
        self._draw_footer(canvas, doc)
        canvas.restoreState()

    def _normal_page_header_footer(self, canvas, doc):
        """Draw transparent header with product name alternating left/right and footer for subsequent pages"""
        canvas.saveState()
        
        # Simple transparent header with product name alternating left/right
        canvas.setFont('Helvetica-Bold', 12)
        canvas.setFillColor(colors.HexColor("#0066B3"))  # Blue color matching the brand
        
        product_name = f"{self.product_series} {self.model_name}"
        
        # Alternate position: even pages (2,4,6...) = left, odd pages (3,5,7...) = right
        if doc.page % 2 == 0:  # Even pages: left side
            canvas.drawString(self.left_margin, 
                             self.page_height - 0.3*inch,
                             product_name)
        else:  # Odd pages: right side
            canvas.drawRightString(self.page_width - self.right_margin, 
                                 self.page_height - 0.3*inch,
                                 product_name)
        
        # Draw footer with page number on all pages
        self._draw_footer(canvas, doc)
        canvas.restoreState()

    def _draw_footer(self, canvas, doc):
        """Draw footer with specific layout for first page and alternating layout for subsequent pages"""
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        
        if doc.page == 1:
            # First page: Copyright left, page number right
            copyright_text = "©2025 Advanced Energy Industries, Inc."
            page_text = f"{doc.page}"
            
            canvas.setFont('Helvetica', 8)
            canvas.setFillColor(colors.HexColor("#666666"))
            canvas.drawString(self.left_margin, 0.3*inch, copyright_text)
            canvas.drawRightString(self.page_width - self.right_margin, 0.3*inch, page_text)
        else:
            # Subsequent pages: Alternating layout
            page_text = f"{doc.page}"
            website_text = "advancedenergy.com"
            
            if doc.page % 2 == 0:  # Even pages (2, 4, 6...): Page RIGHT, Website LEFT
                canvas.setFont('Helvetica', 8)
                canvas.setFillColor(colors.HexColor("#666666"))
                canvas.drawString(self.left_margin, 0.3*inch, website_text)
                canvas.drawRightString(self.page_width - self.right_margin, 0.3*inch, page_text)
            else:  # Odd pages (3, 5, 7...): Page LEFT, Website RIGHT
                canvas.setFont('Helvetica', 8)
                canvas.setFillColor(colors.HexColor("#666666"))
                canvas.drawString(self.left_margin, 0.3*inch, page_text)
                canvas.drawRightString(self.page_width - self.right_margin, 0.3*inch, website_text)

    def _last_page_header_footer(self, canvas, doc):
        """Draw header image and footer for last page"""
        canvas.saveState()
        
        # Draw the blue geometric header image directly on canvas
        # Use relative path from script location (works on any system)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        header_image_path = os.path.join(script_dir, "blue_geometric_header.png")
        
        try:
            if os.path.exists(header_image_path):
                # Draw image directly on canvas at absolute coordinates
                # This bypasses the frame system and ensures full width
                header_height = 3.5 * inch
                header_y = self.page_height - header_height
                
                # Draw image from absolute left edge (x=0) to absolute right edge
                canvas.drawImage(header_image_path, 
                               0,  # Start at absolute left edge
                               header_y,  # Start at calculated y position
                               width=self.page_width,  # Full page width
                               height=header_height,  # Fixed height
                               preserveAspectRatio=False,  # Force exact dimensions
                               mask='auto')
            else:
                # Image file not found - use fallback
                print(f"⚠️ Warning: blue_geometric_header.png not found at: {header_image_path}")
                header_height = 3.5 * inch
                header_y = self.page_height - header_height
                canvas.setFillColor(colors.HexColor("#0066B3"))
                canvas.rect(0, header_y, self.page_width, header_height, fill=1, stroke=0)
                
        except Exception as e:
            # Fallback: draw blue rectangle if image fails
            print(f"⚠️ Error loading blue_geometric_header.png: {e}")
            header_height = 3.5 * inch
            header_y = self.page_height - header_height
            canvas.setFillColor(colors.HexColor("#0066B3"))
            canvas.rect(0, header_y, self.page_width, header_height, fill=1, stroke=0)
        
        # Draw footer with page number on all pages
        self._draw_footer(canvas, doc)
        canvas.restoreState()

    def has_at_a_glance_section(self):
        """Check if the source PDF contains an 'AT A GLANCE' section"""
        if not self.source_text:
            return False
        
        source_lower = self.source_text.lower()
        # Look for various forms of "at a glance" in the source text
        glance_patterns = [
            'at a glance',
            'at-a-glance', 
            'at a glance:',
            'at-a-glance:',
            'at a glance section',
            'at a glance box'
        ]
        
        for pattern in glance_patterns:
            if pattern in source_lower:
                return True
        
        return False

    def extract_compliance_from_source(self):
        """Extract compliance and safety certifications from source text"""
        # Common compliance patterns to look for
        compliance_patterns = {
            'EMI': ['EMI Class B', 'EMI Class A', 'FCC Part 15', 'CISPR', 'EN55032'],
            'Immunity': ['EN61000', 'EN 61000', 'Immunity'],
            'RoHS': ['RoHS', 'RoHS 3', 'RoHS 2'],
            'PMBus': ['PMBus', 'PM Bus', 'Power Management Bus'],
            'Safety': ['UL', 'CSA', 'TUV', 'IEC', 'EN60950', 'EN62368', '62368-1', 'CCC', 'CB Scheme', 'CE Mark', 'UKCA']
        }
        
        found_compliance = []
        found_safety = []
        
        source_lower = self.source_text.lower()
        
        # Extract compliance items
        for category, patterns in compliance_patterns.items():
            for pattern in patterns:
                if pattern.lower() in source_lower:
                    if category == 'Safety':
                        # Extract safety certifications
                        if 'ul' in pattern.lower() and pattern not in [s.split('■ ')[1] if '■' in s else s for s in found_safety]:
                            if 'en62368' in source_lower or '62368-1' in source_lower:
                                found_safety.append(f"■ UL62368-1")
                            elif 'en60950' in source_lower or '60950-1' in source_lower:
                                found_safety.append(f"■ UL60950-1")
                        elif 'csa' in pattern.lower():
                            found_safety.append(f"■ CSA 62368-1")
                        elif 'tuv' in pattern.lower() or 'tüv' in pattern.lower():
                            found_safety.append(f"■ TUV 62368-1")
                        elif 'ccc' in pattern.lower():
                            found_safety.append(f"■ China CCC")
                        elif 'cb scheme' in pattern.lower():
                            found_safety.append(f"■ CB Scheme Report/Cert")
                        elif 'ce' in pattern.lower():
                            found_safety.append(f"■ CE and UKCA Mark")
                    else:
                        # Extract compliance items
                        item = f"■ {pattern}"
                        if item not in found_compliance:
                            found_compliance.append(item)
        
        # Remove duplicates and limit
        found_compliance = list(dict.fromkeys(found_compliance))[:6]
        found_safety = list(dict.fromkeys(found_safety))[:8]
        
        # Fallback defaults if nothing found
        if not found_compliance:
            found_compliance = ["■ EMI Class B", "■ EN61000 Immunity", "■ RoHS 3"]
        
        if not found_safety:
            found_safety = ["■ UL62368-1", "■ CSA 62368-1", "■ TUV 62368-1", "■ CE and UKCA Mark"]
        
        return found_compliance, found_safety

    def _create_adaptive_at_a_glance_box(self, power_rating, input_voltage, num_outputs, left_column_elements, box_title="AT A GLANCE"):
        """Create AT A GLANCE/DATA SHEET box with adaptive font sizing to ensure it fits on page 1
        
        This method tries building the box at normal size. If it doesn't fit, it reduces
        the font size by 0.5pt increments until it fits or reaches minimum size.
        
        Args:
            power_rating: Power rating value
            input_voltage: Input voltage value
            num_outputs: Number of outputs
            left_column_elements: Elements in the left column (to estimate height)
            box_title: Title for the box ("AT A GLANCE" or "DATA SHEET")
        
        Returns:
            List of elements for the specs box
        """
        from reportlab.platypus import KeepTogether
        
        # Calculate available height for right column on page 1
        # Page height minus header (2.2 inch) minus bottom margin
        available_height = self.page_height - 2.2*inch - self.bottom_margin
        
        # Estimate left column height (rough approximation)
        left_column_height = 0
        for elem in left_column_elements:
            if hasattr(elem, 'wrap'):
                # Get element height
                try:
                    w, h = elem.wrap(self.content_width * 0.62, available_height)
                    left_column_height += h
                except:
                    # If wrap fails, estimate ~15pt per element
                    left_column_height += 15
        
        # Try different font scales, starting from 1.0 and reducing by 0.05 (0.5pt approx)
        font_scale = 1.0
        min_font_scale = 0.7  # Don't go below 70% of original size
        
        while font_scale >= min_font_scale:
            # Create the box with current font scale
            specs_box = self.create_at_a_glance_box(power_rating, input_voltage, num_outputs, font_scale, box_title)
            
            # Estimate box height
            box_height = 0
            for elem in specs_box:
                if hasattr(elem, 'wrap'):
                    try:
                        w, h = elem.wrap(self.content_width * 0.35, available_height)
                        box_height += h
                    except:
                        box_height += 15
            
            # Check if box fits in available space
            # Add 20pt buffer for safety
            if box_height <= (available_height + 20):
                # It fits!
                if font_scale < 1.0:
                    st.info(f"📏 Adjusted {box_title} font size by {int((1.0 - font_scale) * 100)}% to fit on page 1")
                return specs_box
            
            # Reduce font scale by ~0.5pt (approximately 0.05 scale reduction)
            font_scale -= 0.05
        
        # If we reach here, even min size didn't fit - return min size version
        st.warning(f"⚠️ {box_title} box may overflow to page 2 (content too large)")
        return self.create_at_a_glance_box(power_rating, input_voltage, num_outputs, min_font_scale, box_title)

    def create_at_a_glance_box(self, power_rating, input_voltage, num_outputs, font_scale=1.0, box_title="AT A GLANCE"):
        """Create the 'AT A GLANCE' or 'DATA SHEET' info box matching LCM-300 style - CONFIGURABLE
        
        Args:
            font_scale: Multiplier for font sizes (1.0 = normal, 0.9 = 10% smaller, etc.)
            box_title: Title text for the box ("AT A GLANCE" or "DATA SHEET")
        """
        elements = []
        
        # Get scaled font sizes (with font_scale multiplier)
        title_font_size = max(8, int(11 * font_scale))  # Min 8pt
        content_font_size = max(7, 9.5 * font_scale)    # Min 7pt
        label_font_size = max(7, 9.5 * font_scale)      # Min 7pt
        
        # Create scaled styles if not at default scale
        if font_scale != 1.0:
            # Create temporary scaled styles
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.enums import TA_CENTER, TA_LEFT
            
            glance_title_scaled = ParagraphStyle(
                name='GlanceTitleScaled',
                fontName='Helvetica-Bold',
                fontSize=title_font_size,
                textColor=colors.white,
                backColor=colors.HexColor("#5A6C7D"),
                alignment=TA_CENTER,
                spaceBefore=0,
                spaceAfter=0,
                leftIndent=10,
                rightIndent=10,
                leading=max(10, title_font_size + 2)
            )
            
            glance_content_scaled = ParagraphStyle(
                name='GlanceContentScaled',
                fontName='Helvetica',
                fontSize=content_font_size,
                textColor=colors.black,
                leading=max(9, content_font_size + 2.5),
                spaceBefore=0,
                spaceAfter=0,
                leftIndent=0,
                rightIndent=0,
                alignment=TA_LEFT
            )
            
            compliance_label_scaled = ParagraphStyle(
                name='ComplianceLabelScaled',
                fontName='Helvetica-Bold',
                fontSize=label_font_size,
                textColor=colors.black,
                leading=max(9, label_font_size + 2.5),
                spaceBefore=1,
                spaceAfter=1,
                alignment=TA_LEFT
            )
            
            title_style = glance_title_scaled
            content_style = glance_content_scaled
            label_style = compliance_label_scaled
        else:
            title_style = self.styles['GlanceTitle']
            content_style = self.styles['GlanceContent']
            label_style = self.styles['ComplianceLabel']
        
        # Title bar with proper styling (dynamic: "AT A GLANCE" or "DATA SHEET")
        title = Paragraph(box_title, title_style)
        
        # Create title bar as a table for proper background
        title_table = Table([[title]], colWidths=[self.content_width * 0.35])
        title_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#5A6C7D")),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        elements.append(title_table)
        
        # Get configurable field labels and values
        glance_fields = self.style_settings.get('glance_fields', {})
        field1_label = glance_fields.get('field1_label', 'Total Power')
        field1_unit = glance_fields.get('field1_unit', 'W')
        field2_label = glance_fields.get('field2_label', 'Input Voltage')
        field2_value = glance_fields.get('field2_value', input_voltage)
        field3_label = glance_fields.get('field3_label', '# of Outputs')
        field3_value = glance_fields.get('field3_value', num_outputs)
        
        # Info box data in clean table format (matching LCM-300) - CONFIGURABLE
        info_data = [
            [f'<b>{field1_label}</b>', f'{power_rating} {field1_unit}'],
            [f'<b>{field2_label}</b>', field2_value],
            [f'<b>{field3_label}</b>', field3_value]
        ]
        
        # Create clean info table
        table_data = []
        for row in info_data:
            table_data.append([
                Paragraph(row[0], content_style),
                Paragraph(row[1], content_style)
            ])
        
        # Right column width
        right_col_width = self.content_width * 0.35
        col_widths = [right_col_width * 0.52, right_col_width * 0.48]
        
        info_table = Table(table_data, colWidths=col_widths)
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.white),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor("#E0E0E0")),
            ('LINEBELOW', (0, 1), (-1, 1), 1, colors.HexColor("#E0E0E0")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#D0D0D0")),
        ]))
        
        elements.append(info_table)
        elements.append(Spacer(1, 18))
        
        # Extract compliance and safety from source
        compliance_items, safety_items = self.extract_compliance_from_source()
        
        # Add compliance badges section
        compliance_title = Paragraph("<b>Compliance</b>", label_style)
        elements.append(compliance_title)
        elements.append(Spacer(1, 5))
        
        for item in compliance_items:
            elements.append(Paragraph(item, content_style))
            elements.append(Spacer(1, 1))
        
        elements.append(Spacer(1, 12))
        
        # Add safety section
        safety_title = Paragraph("<b>SAFETY</b>", label_style)
        elements.append(safety_title)
        elements.append(Spacer(1, 5))
        
        for item in safety_items:
            elements.append(Paragraph(item, content_style))
            elements.append(Spacer(1, 1))
        
        return elements

    def create_spec_table(self, data_rows, has_header=True):
        """Create a professionally styled specification table using FULL WIDTH consistently"""
        # Convert data to Paragraph objects with HTML sanitization
        table_data = []
        for i, row in enumerate(data_rows):
            cleaned_row = []
            for j, cell in enumerate(row):
                # Sanitize cell content for ReportLab
                cell_str = str(cell).strip()
                # Fix common HTML issues
                cell_str = cell_str.replace('<br>', '<br/>')  # Self-closing br tags
                cell_str = cell_str.replace('<BR>', '<br/>')  # Self-closing BR tags
                cell_str = cell_str.replace('</br>', '')  # Remove closing br tags
                cell_str = cell_str.replace('</BR>', '')  # Remove closing BR tags
                # Replace special characters
                cell_str = cell_str.replace('\xb1', '±')  # Plus-minus symbol
                cell_str = cell_str.replace('\xb0', '°')  # Degree symbol
                cell_str = cell_str.replace('\u2013', '-')  # En dash
                cell_str = cell_str.replace('\u2014', '-')  # Em dash
                
                # Use header style for first row if has_header
                if i == 0 and has_header:
                    cleaned_row.append(Paragraph(cell_str, self.styles['TableHeader']))
                else:
                    cleaned_row.append(Paragraph(cell_str, self.styles['TableCell']))
            table_data.append(cleaned_row)
        
        # ALWAYS use full content width for consistent table alignment
        num_cols = len(table_data[0]) if table_data else 1
        
        # Calculate column widths based on number of columns
        # First column (Parameter) gets 35%, rest split evenly
        if num_cols == 2:
            col_widths = [self.content_width * 0.40, self.content_width * 0.60]
        elif num_cols == 3:
            col_widths = [self.content_width * 0.40, self.content_width * 0.30, self.content_width * 0.30]
        elif num_cols == 4:
            # Parameter: 35%, Min/Typ/Max: 21.67% each
            col_widths = [self.content_width * 0.35, self.content_width * 0.2167, 
                         self.content_width * 0.2167, self.content_width * 0.2166]
        elif num_cols == 5:
            # Parameter: 30%, others: 17.5% each
            col_widths = [self.content_width * 0.30, self.content_width * 0.175, 
                         self.content_width * 0.175, self.content_width * 0.175, 
                         self.content_width * 0.175]
        else:
            # Equal distribution for other cases
            col_widths = [self.content_width / num_cols] * num_cols
        
        table = Table(table_data, colWidths=col_widths, repeatRows=1 if has_header else 0)
        
        style_commands = [
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),  # All cells centered
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]
        
        if has_header:
            style_commands.extend([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0066B3")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),  # Center all headers
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('TOPPADDING', (0, 0), (-1, 0), 10),
            ])
            
            # Alternating row colors for data rows
            for i in range(1, len(table_data)):
                bg_color = colors.HexColor("#F8F9FA") if i % 2 == 0 else colors.white
                style_commands.append(
                    ('BACKGROUND', (0, i), (-1, i), bg_color)
                )
        
        # Stronger grid lines for better visibility
        style_commands.append(('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#BBBBBB")))
        
        table.setStyle(TableStyle(style_commands))
        return table

    def parse_markdown_to_reportlab(self, text):
        """Parse markdown content into ReportLab elements with INTELLIGENT PAGE BREAKING"""
        elements = []
        lines = text.strip().split('\n')
        i = 0
        first_image_skipped = False  # Track if we've skipped the product image
        
        # Additional filtering for company information that might slip through
        filtered_lines = []
        for line in lines:
            line_lower = line.lower()
            # Skip any remaining company information
            if any(company_text in line_lower for company_text in [
                'powersales@aei.com', 'productsupport.ep@aei.com', 
                'advancedenergy.com', '+1 888 412 7832',
                'precision | power | performance', 'specifications are subject to change',
                'for international contact information', 'sales support', 'technical support',
                'advanced energy industries', 'all rights reserved', 'u.s. trademarks',
                'about advanced energy', 'devoted more than three decades',
                'precision power conversion', 'mission-critical applications'
            ]):
                continue
            filtered_lines.append(line)
        
        lines = filtered_lines
        
        while i < len(lines):
            line = lines[i]
            
            # ============ INTELLIGENT TABLE HANDLING ============
            # Keep tables intact - avoid splitting across pages
            if line.strip().startswith('|') and '|' in line:
                table_lines = []
                while i < len(lines) and lines[i].strip().startswith('|') and '|' in lines[i]:
                    table_lines.append(lines[i])
                    i += 1
                
                # Parse table data with better error handling
                table_data = []
                for tbl_line in table_lines:
                    # Skip separator lines (|---|---|)
                    if re.match(r'\|[\s\-:]+\|', tbl_line):
                        continue
                    # Split by | and clean up
                    parts = tbl_line.split('|')
                    # Remove empty first/last elements from split
                    cells = [cell.strip() for cell in parts if cell.strip()]
                    if cells:  # Only add non-empty rows
                        table_data.append(cells)
                
                if table_data and len(table_data) > 0:
                    # Ensure all rows have the same number of columns
                    max_cols = max(len(row) for row in table_data)
                    normalized_data = []
                    for row in table_data:
                        # Pad rows that are too short
                        while len(row) < max_cols:
                            row.append('')
                        # Trim rows that are too long
                        normalized_data.append(row[:max_cols])
                    
                    # INTELLIGENT: Wrap table in KeepTogether to prevent splitting
                    table_element = self.create_spec_table(normalized_data, has_header=True)
                    elements.append(KeepTogether([table_element]))
                    elements.append(Spacer(1, 12))
                continue
            
            # ============ AT A GLANCE SECTION HANDLING ============
            # Handle "AT A GLANCE" section - exact format from PDFs
            if line.strip().upper().startswith('AT A GLANCE'):
                elements.append(Spacer(1, 12))
                elements.append(Paragraph("AT A GLANCE", self.styles['AtAGlanceHeader']))
                elements.append(Spacer(1, 8))
                
                # Create specs box - exact format from PDFs
                specs_data = [
                    ['Total Power', f'{self.power_rating} W'],
                    ['Input Voltage', '85 to 264 VAC'],
                    ['# of Outputs', 'Single']
                ]
                
                specs_table = Table(specs_data, colWidths=[1.5*inch, 2*inch])
                specs_table.setStyle(TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8F9FA')),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E9ECEF'))
                ]))
                
                elements.append(specs_table)
                elements.append(Spacer(1, 12))
                
                # Skip to next section
                i += 1
                while i < len(lines) and not lines[i].strip().startswith('##') and not lines[i].strip().startswith('SPECIAL FEATURES'):
                    i += 1
                continue
            
            # ============ SMART IMAGE PLACEMENT ============
            # Images with captions stay together (already implemented)
            image_match = re.search(r'\[IMAGE:\s*(.*?),\s*caption:\s*"(.*?)"\]', line.strip())
            if image_match:
                filename, original_caption = image_match.groups()
                filename = filename.strip()
                
                # Check if image is excluded
                excluded_images = getattr(self, 'excluded_images', set())
                if filename in excluded_images:
                    i += 1
                    continue  # Skip excluded images
                
                # Skip the selected header image to prevent duplication
                if self.header_image_index < len(self.extracted_images):
                    header_image_filename = self.extracted_images[self.header_image_index]['filename']
                    if not first_image_skipped and filename == header_image_filename:
                        st.info(f"🔄 Skipping {filename} from content (already used in header)")
                        first_image_skipped = True
                        i += 1
                        continue
                
                final_caption = self.edited_captions.get(filename, original_caption)
                
                img_data = next((img['data'] for img in self.extracted_images 
                               if img['filename'] == filename), None)
                
                if img_data:
                    # Annotate image if labels present
                    labels = self.image_labels.get(filename, [])
                    annotated_data = annotate_image(img_data, labels)
                    try:
                        # Use content_width for proper full-width images
                        img = RLImage(io.BytesIO(annotated_data), width=self.content_width * 0.9, 
                                     height=4*inch, kind='proportional')
                        caption_p = Paragraph(final_caption, self.styles['Caption'])
                        
                        elements.append(Spacer(1, 10))
                        # INTELLIGENT: Image + caption stay together (already done)
                        elements.append(KeepTogether([img, Spacer(1, 6), caption_p]))
                        elements.append(Spacer(1, 10))
                    except Exception as e:
                        st.warning(f"Could not render image {filename}: {e}")
                
                i += 1
                continue
            
            # ============ INTELLIGENT SECTION HANDLING ============
            # Keep section headers with their content, prevent orphan headers
            processed_line = process_line_for_styles(line)
            if line.startswith('## '):
                section_text = line[3:].strip()
                section_header = Paragraph(section_text, self.styles['SectionHeader'])
                
                # Look ahead to collect content that belongs with this section
                section_content = [Spacer(1, 6), section_header, Spacer(1, 4)]
                j = i + 1
                content_items = 0
                
                # Collect items until next section or end (max 5 items to keep together)
                while j < len(lines) and content_items < 5:
                    next_line = lines[j]
                    
                    # Stop at next major section
                    if next_line.startswith('## '):
                        break
                    
                    # Stop at tables (they're handled separately)
                    if next_line.strip().startswith('|'):
                        break
                    
                    # Stop at images (they're handled separately)
                    if '[IMAGE:' in next_line:
                        break
                    
                    # Add subsection headers
                    if next_line.startswith('### '):
                        subsection_text = next_line[4:].strip()
                        section_content.append(Spacer(1, 2))
                        section_content.append(Paragraph(subsection_text, self.styles['SubsectionHeader']))
                        content_items += 1
                        j += 1
                        continue
                    
                    # Add bullet points
                    if next_line.strip().startswith(('-', '•', '*')) and next_line.strip()[1:].strip():
                        bullet_text = next_line.strip()[1:].strip()
                        bullet_para = f"<bullet>•</bullet>&nbsp;&nbsp;{process_line_for_styles(bullet_text)}"
                        section_content.append(Paragraph(bullet_para, self.styles['BulletPoint']))
                        content_items += 1
                        j += 1
                        continue
                    
                    # Add regular text
                    if next_line.strip():
                        section_content.append(Paragraph(process_line_for_styles(next_line), self.styles['CustomBody']))
                        content_items += 1
                        j += 1
                        continue
                    
                    # Skip empty lines but don't count them
                    if next_line.strip() == '':
                        j += 1
                        continue
                    
                    break
                
                # INTELLIGENT: Keep section header with first few content items
                if len(section_content) > 3:  # If we have header + some content
                    elements.append(KeepTogether(section_content))
                    i = j  # Skip the lines we've already processed
                    continue
                else:
                    # Just add header if no content found
                    elements.extend(section_content)
                    i += 1
                    continue
            
            # ============ INTELLIGENT SUBSECTION HANDLING ============
            elif line.startswith('### '):
                subsection_text = line[4:].strip()
                subsection_header = Paragraph(subsection_text, self.styles['SubsectionHeader'])
                
                # Look ahead for immediate content (prevent orphan subsection headers)
                subsection_content = [Spacer(1, 2), subsection_header]
                j = i + 1
                items_added = 0
                
                # Add next 2-3 items to keep with subsection header
                while j < len(lines) and items_added < 3:
                    next_line = lines[j]
                    
                    # Stop at next header or table or image
                    if next_line.startswith(('#', '|')) or '[IMAGE:' in next_line:
                        break
                    
                    # Add content
                    if next_line.strip().startswith(('-', '•', '*')) and next_line.strip()[1:].strip():
                        bullet_text = next_line.strip()[1:].strip()
                        bullet_para = f"<bullet>•</bullet>&nbsp;&nbsp;{process_line_for_styles(bullet_text)}"
                        subsection_content.append(Paragraph(bullet_para, self.styles['BulletPoint']))
                        items_added += 1
                        j += 1
                        continue
                    
                    if next_line.strip():
                        subsection_content.append(Paragraph(process_line_for_styles(next_line), self.styles['CustomBody']))
                        items_added += 1
                        j += 1
                        continue
                    
                    if next_line.strip() == '':
                        j += 1
                        continue
                    
                    break
                
                # INTELLIGENT: Keep subsection header with content
                if items_added > 0:
                    elements.append(KeepTogether(subsection_content))
                    i = j
                    continue
                else:
                    elements.extend(subsection_content)
                    i += 1
                    continue
            
            # ============ INTELLIGENT BULLET LIST HANDLING ============
            # Keep bullet lists together - prevent lists from breaking awkwardly
            elif line.strip().startswith(('-', '•', '*')) and line.strip()[1:].strip():
                bullet_list = []
                
                # Collect all consecutive bullets
                while i < len(lines):
                    current_line = lines[i]
                    
                    # Check if it's a bullet
                    if current_line.strip().startswith(('-', '•', '*')) and current_line.strip()[1:].strip():
                        bullet_text = current_line.strip()[1:].strip()
                        bullet_para = f"<bullet>•</bullet>&nbsp;&nbsp;{process_line_for_styles(bullet_text)}"
                        bullet_list.append(Paragraph(bullet_para, self.styles['BulletPoint']))
                        i += 1
                    elif current_line.strip() == '':
                        # Skip empty lines within the list
                        i += 1
                        # Check if next line is still a bullet
                        if i < len(lines) and lines[i].strip().startswith(('-', '•', '*')):
                            continue
                        else:
                            break
                    else:
                        # Not a bullet, end of list
                        break
                
                # INTELLIGENT: Keep entire bullet list together
                if len(bullet_list) > 1:
                    elements.append(KeepTogether(bullet_list))
                elif len(bullet_list) == 1:
                    elements.append(bullet_list[0])
                
                continue
            
            # ============ PREVENT WIDOWS/ORPHANS ============
            # Skip empty lines to reduce excess spacing
            elif line.strip() == '':
                pass  # Skip empty lines
            
            # Handle regular text with widow/orphan prevention
            elif line.strip():
                para = Paragraph(processed_line, self.styles['CustomBody'])
                
                # Look ahead: if next line is a header, keep this paragraph with it
                if i + 1 < len(lines) and lines[i + 1].startswith('#'):
                    # This paragraph should stay with the next header
                    elements.append(para)
                else:
                    elements.append(para)
            
            i += 1
        
        return elements
    
    def create_inline_specs_table(self, power_rating, input_voltage, num_outputs):
        """
        Create inline DATA SHEET specs table matching AT A GLANCE styling.
        Uses same gray header and professional layout as AT A GLANCE box.
        """
        elements = []
        
        # Title bar with gray background (matching AT A GLANCE)
        title = Paragraph("DATA SHEET", self.styles['GlanceTitle'])
        
        # Use same width as AT A GLANCE for consistency (matches right frame width)
        box_width = self.content_width * 0.35  # 35% of page width (matches right frame)
        
        # Create title bar as a table with gray background
        title_table = Table([[title]], colWidths=[box_width])
        title_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#5A6C7D")),  # Same gray as AT A GLANCE
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        elements.append(title_table)
        
        # Create specs data in same format as AT A GLANCE
        info_data = [
            ['<b>Total Power</b>', f'{power_rating} W'],
            ['<b>Input Voltage</b>', input_voltage],
            ['<b># of Outputs</b>', num_outputs]
        ]
        
        # Create clean info table matching AT A GLANCE styling
        table_data = []
        for row in info_data:
            table_data.append([
                Paragraph(row[0], self.styles['GlanceContent']),
                Paragraph(row[1], self.styles['GlanceContent'])
            ])
        
        # Column widths matching AT A GLANCE proportions
        col_widths = [box_width * 0.52, box_width * 0.48]
        
        info_table = Table(table_data, colWidths=col_widths)
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.white),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LINEBELOW', (0, 0), (-1, 0), 1, colors.HexColor("#E0E0E0")),  # Light gray lines
            ('LINEBELOW', (0, 1), (-1, 1), 1, colors.HexColor("#E0E0E0")),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#D0D0D0")),  # Light gray border
        ]))
        
        elements.append(info_table)
        elements.append(Spacer(1, 18))
        
        # Extract compliance and safety from source
        compliance_items, safety_items = self.extract_compliance_from_source()
        
        # Add compliance badges section (matching AT A GLANCE)
        if compliance_items:
            compliance_title = Paragraph("<b>Compliance</b>", self.styles['ComplianceLabel'])
            elements.append(compliance_title)
            elements.append(Spacer(1, 5))
            
            for item in compliance_items:
                elements.append(Paragraph(item, self.styles['GlanceContent']))
                elements.append(Spacer(1, 1))
            
            elements.append(Spacer(1, 12))
        
        # Add safety section (matching AT A GLANCE)
        if safety_items:
            safety_title = Paragraph("<b>SAFETY</b>", self.styles['ComplianceLabel'])
            elements.append(safety_title)
            elements.append(Spacer(1, 5))
            
            for item in safety_items:
                elements.append(Paragraph(item, self.styles['GlanceContent']))
                elements.append(Spacer(1, 1))
        
        return elements

    def create_last_page(self):
        """Create the last page with hardcoded blue geometric header and company information"""
        elements = []
        
        # Add page break to ensure this is on a new page with no header space
        elements.append(NextPageTemplate('LastPage'))
        elements.append(PageBreak())
        
        # Header image is drawn directly on canvas in _last_page_header_footer
        # using relative path that works on any system
        
        # Image is now drawn directly on canvas in _last_page_header_footer
        # This ensures it stretches to the absolute edges of the page
        # Add spacer to push content below the header image (3.5 inches)
        elements.append(Spacer(1, 3.5*inch + 0.2*inch))  # Header height + small buffer
        
        # Create two-column layout for company information
        col_width = self.content_width * 0.48
        col_gap = self.content_width * 0.04
        
        # Left column - Contact Information
        left_elements = []
        
        # Advanced Energy logo with orange triangle (matching the design)
        logo_text = Paragraph('<font color="#FF6600" size="16">▲</font> <b>Advanced<br/>Energy</b>', self.styles['CustomBody'])
        left_elements.append(logo_text)
        left_elements.append(Spacer(1, 15))
        
        # Contact information (matching the image format)
        contact_info = [
            "For international contact information,",
            "visit advancedenergy.com.",
            "",
            "powersales@aei.com (Sales Support)",
            "productsupport.ep@aei.com (Technical Support)",
            "",
            "+1 888 412 7832"
        ]
        
        for line in contact_info:
            if line.strip():
                left_elements.append(Paragraph(line, self.styles['CustomBody']))
            else:
                left_elements.append(Spacer(1, 6))
        
        # Right column - About Advanced Energy
        right_elements = []
        
        # About heading
        about_heading = Paragraph("<b>ABOUT ADVANCED ENERGY</b>", self.styles['SubsectionHeader'])
        right_elements.append(about_heading)
        right_elements.append(Spacer(1, 10))
        
        # About text
        about_text = """Advanced Energy (AE) has devoted more than three decades to perfecting power for its global customers. AE designs and manufactures highly engineered, precision power conversion, measurement and control solutions for mission-critical applications and processes."""
        
        right_elements.append(Paragraph(about_text, self.styles['CustomBody']))
        right_elements.append(Spacer(1, 10))
        
        about_text2 = """Our products enable customer innovation in complex applications for a wide range of industries including semiconductor equipment, industrial, manufacturing, telecommunications, data center computing, and medical. With deep applications know-how and responsive service and support across the globe, we build collaborative partnerships to meet rapid technological developments, propel growth for our customers, and innovate the future of power."""
        
        right_elements.append(Paragraph(about_text2, self.styles['CustomBody']))
        right_elements.append(Spacer(1, 15))
        
        # Tagline (matching the image format)
        tagline = Paragraph("<b>PRECISION | POWER | PERFORMANCE | TRUST</b>", self.styles['SubsectionHeader'])
        right_elements.append(tagline)
        right_elements.append(Spacer(1, 15))
        
        # Add legal text to right column below tagline
        legal_text = """Specifications are subject to change without notice. Not responsible for errors or omissions. ©2025 Advanced Energy Industries, Inc. All rights reserved. Advanced Energy®, AE® and Artesyn™ are U.S. trademarks of Advanced Energy Industries, Inc."""
        legal_para = Paragraph(legal_text, self.styles['CustomBody'])
        right_elements.append(legal_para)
        
        # Create table for two-column layout
        table_data = [
            [left_elements, right_elements]
        ]
        
        two_col_table = Table(table_data, colWidths=[col_width, col_width])
        two_col_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (0, 0), 0),
            ('RIGHTPADDING', (0, 0), (0, 0), col_gap),
            ('LEFTPADDING', (1, 0), (1, 0), col_gap),
            ('RIGHTPADDING', (1, 0), (1, 0), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]))
        
        elements.append(two_col_table)
        
        return elements
    
    def _process_element_with_styling(self, element, temp_dir, section_context=None):
        """
        Process a single element from exact structure with FULL styling.
        Returns a list of flowables (paragraph, image, table, etc.) with proper styling.
        """
        elements = []
        elem_type = element.get('type')
        
        if elem_type == 'section_header':
            # Use styled section header
            content = element['content']
            elements.append(Paragraph(f"<b>{content}</b>", self.styles['SectionHeader']))
            elements.append(Spacer(1, 0.15*inch))
            
        elif elem_type == 'subsection_header':
            # Use styled subsection header
            content = element['content']
            elements.append(Paragraph(f"<b>{content}</b>", self.styles['SubsectionHeader']))
            elements.append(Spacer(1, 0.1*inch))
            
        elif elem_type == 'text':
            # Use styled body text
            content = element['content']
            # Handle markdown formatting
            content = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', content)
            content = re.sub(r'\*(.*?)\*', r'<i>\1</i>', content)
            content = re.sub(r'`(.*?)`', r'<font face="Courier"><i>\1</i></font>', content)
            
            # Check if bullet point
            if content.startswith('•') or content.startswith('-'):
                elements.append(Paragraph(content, self.styles['BulletPoint']))
            else:
                elements.append(Paragraph(content, self.styles['CustomBody']))
            elements.append(Spacer(1, 0.08*inch))
            
        elif elem_type == 'image':
            # Process image with full styling
            img_filename = element['filename']
            
            # Skip if excluded
            if img_filename in self.excluded_images:
                return elements
            
            # Find image data
            img_data = None
            for img in self.extracted_images:
                if img['filename'] == img_filename:
                    img_data = img
                    break
            
            if img_data:
                try:
                    # Save image to temp
                    img_path = os.path.join(temp_dir, img_filename)
                    with open(img_path, 'wb') as f:
                        f.write(img_data['data'])
                    
                    # Get image dimensions
                    from PIL import Image as PILImage
                    pil_img = PILImage.open(img_path)
                    img_width, img_height = pil_img.size
                    aspect_ratio = img_height / img_width
                    
                    # Calculate display size (responsive)
                    max_width = self.content_width * 0.8
                    display_width = min(max_width, 5*inch)
                    display_height = display_width * aspect_ratio
                    
                    # Limit height
                    if display_height > 4*inch:
                        display_height = 4*inch
                        display_width = display_height / aspect_ratio
                    
                    # Create image
                    img = RLImage(img_path, width=display_width, height=display_height)
                    elements.append(Spacer(1, 0.1*inch))
                    elements.append(img)
                    
                    # Add caption with styling
                    caption = element.get('caption', '')
                    if not caption and img_filename in self.edited_captions:
                        caption = self.edited_captions[img_filename]
                    
                    if caption:
                        elements.append(Spacer(1, 0.05*inch))
                        caption_para = Paragraph(f"<i>{caption}</i>", self.styles['Caption'])
                        elements.append(caption_para)
                    
                    # Add labels if any
                    if img_filename in self.image_labels and self.image_labels[img_filename]:
                        labels_text = ", ".join(self.image_labels[img_filename])
                        elements.append(Spacer(1, 0.05*inch))
                        label_para = Paragraph(f"<font color='#666666' size='8'>{labels_text}</font>", self.styles['CustomBody'])
                        elements.append(label_para)
                    
                    elements.append(Spacer(1, 0.15*inch))
                    
                except Exception as e:
                    st.warning(f"Could not process image {img_filename}: {e}")
        
        elif elem_type == 'table':
            # Process table with full styling
            table_lines = element.get('lines', [])
            table_data = []
            
            for line in table_lines:
                cells = [c.strip() for c in line.split('|') if c.strip()]
                if cells:
                    table_data.append(cells)
            
            if table_data:
                # Calculate column widths dynamically
                num_cols = len(table_data[0])
                col_width = self.content_width / num_cols
                col_widths = [col_width] * num_cols
                
                # Create styled table
                t = Table(table_data, colWidths=col_widths, repeatRows=1)
                t.setStyle(TableStyle([
                    # Header styling
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                    ('TOPPADDING', (0, 0), (-1, 0), 10),
                    ('LEFTPADDING', (0, 0), (-1, -1), 8),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                    # Body styling
                    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f5f5')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f9f9f9')]),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
                    ('TOPPADDING', (0, 1), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
                ]))
                
                elements.append(Spacer(1, 0.1*inch))
                elements.append(t)
                elements.append(Spacer(1, 0.15*inch))
        
        return elements
    
    def build_pdf_from_exact_structure(self, temp_dir):
        """
        Build PDF using exact structure for positioning but with FULL styling/branding.
        This combines the best of both worlds: exact positioning + professional styling.
        """
        from reportlab.platypus import PageBreak
        
        story = []
        
        # Track current section for context
        current_section = None
        elements_on_page = 0
        sections_processed = 0
        
        # Process each element from exact structure
        for element in self.exact_structure.get('elements', []):
            elem_type = element.get('type')
            
            # Track section context
            if elem_type == 'section_header':
                current_section = element.get('content')
                sections_processed += 1
                
                # Add page break after every 2-3 sections (not too often)
                if sections_processed > 0 and sections_processed % 3 == 0 and elements_on_page > 15:
                    story.append(PageBreak())
                    elements_on_page = 0
            
            # Process element with full styling
            styled_elements = self._process_element_with_styling(element, temp_dir, current_section)
            story.extend(styled_elements)
            
            elements_on_page += len(styled_elements)
        
        # Add professional last page (contact info + about company)
        story.extend(self.create_last_page())
        
        # Build PDF (headers/footers added automatically by template system)
        self.build(story)
        return self.filename.getvalue()

    def build_pdf(self, llm_response, temp_dir):
        """Build the final PDF with DYNAMIC layout based on detected source structure"""
        # Check if we should use exact structure
        if self.exact_structure and len(self.exact_structure.get('elements', [])) > 0:
            st.info("🎯 Using exact structure with full styling and branding...")
            return self.build_pdf_from_exact_structure(temp_dir)
        
        # Otherwise, use legacy method
        st.info("⚙️ Using legacy PDF builder...")
        story = []
        
        # Get source structure (use default if not available)
        structure = self.source_structure if self.source_structure else {
            'layout_type': 'at_a_glance',
            'page1_sections': [],
            'has_images_early': False,
            'estimated_page1_lines': 40,
            'two_column_page1': True
        }
        
        st.info(f"📄 Building PDF with {structure['layout_type'].upper()} layout...")
        
        # Clean up markdown artifacts
        main_content = llm_response.strip()
        main_content = re.sub(r'^```markdown\s*\n', '', main_content, flags=re.MULTILINE)
        main_content = re.sub(r'^```\s*\n', '', main_content, flags=re.MULTILINE)
        main_content = re.sub(r'\n```\s*$', '', main_content, flags=re.MULTILINE)
        main_content = main_content.strip()
        
        # Handle graph data if present
        graph_data_match = re.search(r'\[GRAPH_DATA:\s*(.*?)\]', main_content, re.DOTALL)
        
        if graph_data_match:
            try:
                graph_data = json.loads(graph_data_match.group(1))
                graph_filename = generate_efficiency_graph(graph_data, temp_dir)
                if graph_filename:
                    main_content = main_content.replace(
                        graph_data_match.group(0),
                        f'[IMAGE: {graph_filename}, caption: "Efficiency vs. Load for {self.model_name}"]'
                    )
                    with open(os.path.join(temp_dir, graph_filename), 'rb') as f:
                        self.extracted_images.append({
                            'filename': graph_filename,
                            'data': f.read()
                        })
            except Exception as e:
                st.warning(f"Failed to process graph data: {e}")
        
        # DYNAMIC PAGE 1 EXTRACTION based on source structure
        lines = main_content.split('\n')
        first_page_content = []
        remaining_content = []
        skipped_images = []  # Collect images skipped from page 1 (only if source doesn't have them)
        section_count = 0
        skip_at_a_glance = False
        found_description = False
        found_target_sections = 0  # Track how many of the page1_sections we've found
        target_sections = structure.get('page1_sections', [])
        bullet_count = 0  # Track bullet points in features section
        seen_paragraphs = set()  # Track seen paragraphs to prevent duplication
        allow_images_on_page1 = structure.get('has_images_early', False)
        
        # Dynamic line limit based on detected structure
        # USER REQUEST: No artificial page limits - use ALL content!
        max_page1_lines = 999  # Effectively unlimited for page 1
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            line_lower = line_stripped.lower()
            
            # Skip ONLY markdown title headers (# Title) at the very beginning
            if i < 5 and line.startswith('# ') and not line.startswith('## '):
                continue
            
            # Mark when we hit actual description text (long paragraph)
            # USER REQUEST: Don't skip content! Keep descriptions!
            if not found_description and len(line_stripped) > 40 and not line_stripped.startswith(('#', '|', '-', '•', '*')):
                found_description = True
            
            # Skip "AT A GLANCE" section (we create this in the right column)
            if 'AT A GLANCE' in line.upper() or 'AT-A-GLANCE' in line.upper():
                skip_at_a_glance = True
                continue
            
            # Skip "DATA SHEET" inline specs if in inline layout (we create this in the right column)
            if structure.get('layout_type') == 'inline' and ('DATA SHEET' in line.upper() or 'DATASHEET' in line.upper()):
                # Skip this line - specs will be in the DATA SHEET box
                continue
            
            # Skip "ABOUT ADVANCED ENERGY" section (we create this in the last page)
            if 'ABOUT ADVANCED ENERGY' in line.upper() or 'ABOUT ADVANCED' in line.upper():
                continue
            
            # Skip Safety & Compliance sections if we have AT A GLANCE layout (they're in the box already)
            # Check if this is an AT A GLANCE layout
            is_at_a_glance = structure.get('two_column_page1', False)
            if is_at_a_glance:
                # Check for section headers (## format)
                if (line_stripped.startswith('## SAFETY') or 
                    line_stripped.startswith('## Safety') or
                    line_stripped.startswith('## COMPLIANCE') or
                    line_stripped.startswith('## Compliance') or
                    line_stripped.startswith('## SAFETY & COMPLIANCE') or
                    line_stripped.startswith('## Safety & Compliance') or
                    line_stripped.startswith('## SAFETY AND COMPLIANCE') or
                    line_stripped.startswith('## Safety and Compliance')):
                    # Skip this section and all content until next ## header
                    skip_at_a_glance = True
                    continue
                # Also check for non-header format (just bold text without ##)
                elif (line_stripped in ['Compliance', 'COMPLIANCE', 'Safety', 'SAFETY', 
                                       'SAFETY & COMPLIANCE', 'Safety & Compliance',
                                       'SAFETY AND COMPLIANCE', 'Safety and Compliance'] or
                      line_stripped.startswith('**Compliance**') or 
                      line_stripped.startswith('**COMPLIANCE**') or
                      line_stripped.startswith('**Safety**') or
                      line_stripped.startswith('**SAFETY**')):
                    # Skip this and subsequent bullet points
                    skip_at_a_glance = True
                    continue
                elif skip_at_a_glance:
                    # Check if we've reached a new section
                    if line_stripped.startswith('## '):
                        # Found next section, stop skipping
                        skip_at_a_glance = False
                        # Don't continue - process this line
                    elif (line_stripped.startswith(('-', '•', '*', '■')) or  # Bullet points
                          line_stripped == '' or  # Empty lines
                          line_stripped.startswith('**') or  # Bold text
                          'EMI' in line_stripped or 'RoHS' in line_stripped or 
                          'EN61000' in line_stripped or 'EN 61000' in line_stripped or
                          'UL' in line_stripped or 'CSA' in line_stripped or 
                          'TUV' in line_stripped or 'TÜV' in line_stripped or
                          'IEC' in line_stripped or 'CCC' in line_stripped or
                          'CB Scheme' in line_stripped or 'CE Mark' in line_stripped or
                          'UKCA' in line_stripped or 'PMBus' in line_stripped or
                          'Class B' in line_stripped or 'Class A' in line_stripped):
                        # Still in safety/compliance section content, keep skipping
                        continue
                    else:
                        # Different content, stop skipping
                        skip_at_a_glance = False
            
            # Skip company contact information (we create this in the last page)
            if any(contact_text in line_lower for contact_text in [
                'powersales@aei.com', 'productsupport.ep@aei.com', 
                'advancedenergy.com', '+1 888 412 7832',
                'precision | power | performance', 'specifications are subject to change',
                'for international contact information', 'sales support', 'technical support',
                'advanced energy industries', 'all rights reserved', 'u.s. trademarks'
            ]):
                continue
            
            # Skip duplicate paragraphs about Advanced Energy
            if ('advanced energy' in line_lower and 
                ('devoted more than three decades' in line_lower or 
                 'precision power conversion' in line_lower or
                 'mission-critical applications' in line_lower or
                 'customer innovation' in line_lower or
                 'collaborative partnerships' in line_lower or
                 'propel growth' in line_lower)):
                continue
            
            # Skip any line that starts with "Advanced Energy" (company info) - but NOT product descriptions
            if (line_stripped.startswith('Advanced Energy') and len(line_stripped) > 20 and 
                not ('artesyn' in line_lower or 'power adapter' in line_lower or 'power supply' in line_lower or 
                     'bulk front end' in line_lower or 'embedded power' in line_lower)):
                continue
            
            # DYNAMIC IMAGE HANDLING: Allow images on page 1 if source has them
            if '[IMAGE:' in line or '[GRAPH_DATA:' in line:
                # Check if this is the header image - if so, skip it completely
                if '[IMAGE:' in line:
                    image_match = re.search(r'\[IMAGE:\s*(.*?),\s*caption:\s*"(.*?)"\]', line.strip())
                    if image_match:
                        filename = image_match.groups()[0].strip()
                        if self.header_image_index < len(self.extracted_images):
                            header_image_filename = self.extracted_images[self.header_image_index]['filename']
                            if filename == header_image_filename:
                                continue  # Skip completely, don't add to skipped_images
                
                # If source has images early, allow them on page 1
                if allow_images_on_page1 and found_description:
                    first_page_content.append(line)
                    continue
                else:
                    # Otherwise, save for page 2
                    skipped_images.append(line)
                    continue
            
            # Stop at tables - they go to page 2
            elif line_stripped.startswith('|'):
                remaining_content.extend(lines[i:])
                break
            
            # DYNAMIC SECTION TRACKING based on detected page 1 sections
            elif line.startswith('## '):
                section_name = line[3:].strip()
                section_name_upper = section_name.upper()
                
                # Check if this section should be on page 1 based on detected structure
                is_page1_section = False
                if target_sections:
                    # Check if current section matches any target page 1 sections
                    is_page1_section = any(
                        section_name_upper == target.upper() or 
                        section_name_upper in target.upper() or 
                        target.upper() in section_name_upper
                        for target in target_sections
                    )
                else:
                    # Fallback: check if this is a typical page 1 section
                    is_page1_section = any(keyword in section_name_upper for keyword in 
                        ['FEATURE', 'OVERVIEW', 'DESCRIPTION', 'HIGHLIGHTS', 'INTRODUCTION'])
                
                if is_page1_section and found_target_sections < len(target_sections or [1]):
                    # This section belongs on page 1
                    found_target_sections += 1
                    first_page_content.append(line)
                else:
                    # This section goes to page 2
                    remaining_content.extend(lines[i:])
                    break
            
            # Include content: description + detected page 1 sections
            elif found_description or found_target_sections > 0:
                if '[IMAGE:' not in line and '[GRAPH_DATA:' not in line:
                    # Prevent paragraph duplication by tracking seen content
                    if line_stripped and len(line_stripped) > 50:  # Only check substantial paragraphs
                        if line_stripped in seen_paragraphs:
                            st.info(f"🔄 Skipping duplicate paragraph: {line_stripped[:50]}...")
                            continue
                        seen_paragraphs.add(line_stripped)
                    
                    # Count bullets if we're in a section
                    if found_target_sections > 0 and line_stripped.startswith(('-', '•', '*')):
                        bullet_count += 1
                    
                    first_page_content.append(line)
                    
                    # USER REQUEST: NO LIMITS! Use all content!
                    # Removed bullet count limit and page line limits
        
        # Fallback: if nothing found, take first meaningful content (without images)
        if not first_page_content or len(first_page_content) < 5:
            fallback_seen_paragraphs = set()  # Track paragraphs in fallback too
            for i, line in enumerate(lines):
                # Skip title junk at top and images
                if i < 5 and (line.startswith('# ') or len(line.strip()) < 40):
                    continue
                if '[IMAGE:' in line or '[GRAPH_DATA:' in line:
                    # Check if this is the header image - if so, skip it completely
                    if '[IMAGE:' in line:
                        image_match = re.search(r'\[IMAGE:\s*(.*?),\s*caption:\s*"(.*?)"\]', line.strip())
                        if image_match:
                            filename = image_match.groups()[0].strip()
                            if self.header_image_index < len(self.extracted_images):
                                header_image_filename = self.extracted_images[self.header_image_index]['filename']
                            if filename == header_image_filename:
                                continue  # Skip completely
                    skipped_images.append(line)
                    continue
                
                # Prevent paragraph duplication in fallback too
                line_stripped = line.strip()
                if line_stripped and len(line_stripped) > 50:  # Only check substantial paragraphs
                    if line_stripped in fallback_seen_paragraphs:
                        st.info(f"🔄 Skipping duplicate paragraph in fallback: {line_stripped[:50]}...")
                        continue
                    fallback_seen_paragraphs.add(line_stripped)
                
                first_page_content.append(line)
                # USER REQUEST: No line limit! Use all content until tables
                if line.strip().startswith('|'):
                    remaining_content = lines[i+1:]
                    break
        
        # Add skipped images to the beginning of remaining content
        # This ensures graphs/images appear right after page 1, before specifications
        if skipped_images:
            remaining_content = skipped_images + [''] + remaining_content
        
        # Extract input voltage and outputs from content (for both AT A GLANCE and inline specs)
        # Set smart defaults based on layout type
        if structure.get('layout_type') == 'at_a_glance':
            input_voltage = "85 to 264 VAC"  # Default for AC-DC converters (AT A GLANCE)
        else:
            input_voltage = "36 to 75 V"  # Default for DC-DC converters (DATA SHEET)
        num_outputs = "Single"  # Default
        
        # Try to extract from content
        for line in lines:
            if 'input voltage' in line.lower() or 'input range' in line.lower():
                # Try DC voltage first
                voltage_match = re.search(r'(\d+\s*(?:to|-)\s*\d+\s*(?:V|Vdc|VDC))', line, re.IGNORECASE)
                if voltage_match:
                    input_voltage = voltage_match.group(1)
                else:
                    # Try AC voltage
                    voltage_match = re.search(r'(\d+\s*(?:to|-)\s*\d+\s*(?:VAC|AC))', line, re.IGNORECASE)
                    if voltage_match:
                        input_voltage = voltage_match.group(1)
            if 'output' in line.lower() and ('single' in line.lower() or 'multiple' in line.lower() or 'dual' in line.lower()):
                if 'single' in line.lower():
                    num_outputs = "Single"
                elif 'dual' in line.lower():
                    num_outputs = "Dual"
                elif 'multiple' in line.lower():
                    num_outputs = "Multiple"
        
        # Check if we should create two-column layout (both AT A GLANCE and DATA SHEET use this)
        has_two_column = structure.get('two_column_page1', False)
        
        if has_two_column:
            # Two-column layout: content on LEFT, specs box on RIGHT
            # Parse first page content for left column
            first_page_text = '\n'.join(first_page_content)
            first_page_elements = self.parse_markdown_to_reportlab(first_page_text)
            story.extend(first_page_elements)
            
            # Add FrameBreak to move to right column
            story.append(FrameBreak())
            
            # Add specs box to right column based on layout type
            # Use adaptive font sizing to ensure it fits on page 1
            if structure.get('layout_type') == 'at_a_glance':
                # Add "AT A GLANCE" box with adaptive font sizing
                specs_box = self._create_adaptive_at_a_glance_box(
                    self.power_rating, input_voltage, num_outputs, 
                    first_page_elements,
                    box_title="AT A GLANCE"
                )
                story.extend(specs_box)
            elif structure.get('layout_type') == 'inline':
                # Add "DATA SHEET" box with adaptive font sizing (same content, different title)
                specs_box = self._create_adaptive_at_a_glance_box(
                    self.power_rating, input_voltage, num_outputs,
                    first_page_elements,
                    box_title="DATA SHEET"
                )
                story.extend(specs_box)
        else:
            # Standard single column layout (no specs box)
            first_page_text = '\n'.join(first_page_content)
            first_page_elements = self.parse_markdown_to_reportlab(first_page_text)
            story.extend(first_page_elements)
        
        # Force a page break before adding remaining content
        # This ensures all tables and specifications start on page 2
        story.append(NextPageTemplate('NormalPage'))
        story.append(PageBreak())
        
        # Parse and add remaining content (tables, specifications, etc.)
        if remaining_content:
            remaining_text = '\n'.join(remaining_content)
            remaining_elements = self.parse_markdown_to_reportlab(remaining_text)
            story.extend(remaining_elements)
        
        # Add the last page with company information
        last_page_elements = self.create_last_page()
        story.extend(last_page_elements)
        
        # Build PDF
        self.build(story)
        return self.filename.getvalue()

def capture_exact_structure(pdf_text, images):
    """
    Capture EXACT structure with line-by-line positioning.
    Returns a simple list of elements in order with their exact positions.
    """
    structure = {
        'elements': [],  # List of all elements in exact order
        'metadata': {
            'total_lines': 0,
            'total_images': len(images),
            'total_sections': 0,
            'total_tables': 0
        }
    }
    
    lines = pdf_text.split('\n')
    structure['metadata']['total_lines'] = len(lines)
    
    current_section = None
    in_table = False
    table_lines = []
    table_start_line = 0
    
    for line_num, line in enumerate(lines):
        line_stripped = line.strip()
        
        # Detect section headers (markdown)
        if line_stripped.startswith('## '):
            section_name = line_stripped[3:].strip()
            current_section = section_name
            structure['elements'].append({
                'type': 'section_header',
                'content': section_name,
                'line_number': line_num,
                'level': 1
            })
            structure['metadata']['total_sections'] += 1
            continue
        
        # Detect subsections
        if line_stripped.startswith('### '):
            subsection_name = line_stripped[4:].strip()
            structure['elements'].append({
                'type': 'subsection_header',
                'content': subsection_name,
                'line_number': line_num,
                'level': 2,
                'parent_section': current_section
            })
            continue
        
        # Detect images
        if '[IMAGE_PLACEHOLDER:' in line or '[IMAGE:' in line:
            img_match = re.search(r'\[IMAGE[_PLACEHOLDER]*:\s*([^,\]]+)', line)
            if img_match:
                img_filename = img_match.group(1).strip()
                caption_match = re.search(r'caption:\s*"([^"]*)"', line)
                caption = caption_match.group(1) if caption_match else ""
                
                structure['elements'].append({
                    'type': 'image',
                    'filename': img_filename,
                    'caption': caption,
                    'line_number': line_num,
                    'section': current_section
                })
            continue
        
        # Detect table start/end
        if line_stripped.startswith('|') and '|' in line_stripped[1:]:
            if not in_table:
                in_table = True
                table_start_line = line_num
                table_lines = [line_stripped]
            else:
                table_lines.append(line_stripped)
        elif in_table:
            # Table ended
            # Skip separator lines
            clean_table_lines = [l for l in table_lines if not re.match(r'\|[\s\-:]+\|', l)]
            
            if clean_table_lines:
                structure['elements'].append({
                    'type': 'table',
                    'lines': clean_table_lines,
                    'start_line': table_start_line,
                    'end_line': line_num - 1,
                    'row_count': len(clean_table_lines),
                    'section': current_section
                })
                structure['metadata']['total_tables'] += 1
            
            in_table = False
            table_lines = []
            
            # Process current line as text if it's not empty
            if line_stripped:
                structure['elements'].append({
                    'type': 'text',
                    'content': line_stripped,
                    'line_number': line_num,
                    'section': current_section
                })
        elif line_stripped and not in_table:
            # Regular text
            structure['elements'].append({
                'type': 'text',
                'content': line_stripped,
                'line_number': line_num,
                'section': current_section
            })
    
    return structure

def analyze_source_pdf_structure(pdf_text):
    """
    Analyze the actual structure of the source PDF to preserve it in output.
    
    Returns: Dictionary with structure information:
    {
        'layout_type': 'at_a_glance' | 'inline' | 'standard',
        'page1_sections': list of section names found on page 1,
        'has_images_early': True if images appear before tables,
        'section_order': list of all major sections in order,
        'two_column_page1': True if has AT A GLANCE box,
        'estimated_page1_lines': approximate lines for page 1
    }
    """
    structure = {
        'layout_type': 'standard',
        'page1_sections': [],
        'has_images_early': False,
        'section_order': [],
        'two_column_page1': False,
        'estimated_page1_lines': 0
    }
    
    lines = pdf_text.split('\n')
    text_upper = pdf_text[:3000].upper()
    
    # Detect AT A GLANCE layout (two-column page 1)
    if 'AT A GLANCE' in text_upper or 'AT-A-GLANCE' in text_upper:
        structure['layout_type'] = 'at_a_glance'
        structure['two_column_page1'] = True
    # Detect inline specs layout (DATA SHEET box - also uses two-column layout)
    elif ('DATA SHEET' in text_upper or 'DATASHEET' in text_upper):
        structure['layout_type'] = 'inline'
        structure['two_column_page1'] = True  # Changed to True - use two-column frames
    else:
        structure['layout_type'] = 'standard'
        structure['two_column_page1'] = False
    
    # Extract section order (## headers)
    section_pattern = re.compile(r'^##\s+(.+)$', re.MULTILINE)
    sections = section_pattern.findall(pdf_text)
    structure['section_order'] = [s.strip() for s in sections[:10]]  # First 10 sections
    
    # Detect what's on page 1 (before first table or before line ~40)
    page1_line_count = 0
    found_table = False
    found_image_marker = False
    
    for i, line in enumerate(lines[:100]):  # Check first 100 lines
        line_stripped = line.strip()
        
        # Stop at first table
        if line_stripped.startswith('|') and '---' in lines[min(i+1, len(lines)-1)]:
            found_table = True
            structure['estimated_page1_lines'] = i
            break
        
        # Track sections on page 1
        if line_stripped.startswith('## '):
            section_name = line_stripped[3:].strip()
            if not found_table:
                structure['page1_sections'].append(section_name)
        
        # Check if images appear early (before tables)
        if 'IMAGE:' in line_stripped.upper() or '[IMAGE' in line_stripped.upper():
            found_image_marker = True
        
        page1_line_count += 1
        
        # Heuristic: page 1 is typically first 30-50 lines or until table
        if page1_line_count >= 40 and not found_table:
            structure['estimated_page1_lines'] = 40
            break
    
    structure['has_images_early'] = found_image_marker and not found_table
    
    # If no table found, estimate based on typical page 1 length
    if not found_table and structure['estimated_page1_lines'] == 0:
        structure['estimated_page1_lines'] = min(page1_line_count, 40)
    
    return structure

def generate_multimodal_datasheet(user_input, pdf_text, images):
    """
    Generate datasheet using HYBRID approach with DYNAMIC LAYOUT PRESERVATION:
    - GPT-4o Vision (OpenAI): Detailed technical image analysis (extracts dimensions, specs, part numbers)
    - Gemini Pro 1.5 (Google): High-quality text generation with 2M token context window
    
    Features:
    - Auto-detects and preserves source PDF structure
    - Adapts to ANY datasheet format (AT A GLANCE, inline, standard)
    - Optional intelligent scaling if model numbers detected
    - Preserves exact section order and placement
    - Extracts exact specifications without invention
    - Cost-effective: ~$0.10-0.20 per datasheet (85-90% accuracy)
    """
    try:
        # STEP 0: Analyze source PDF structure
        st.info("📋 Step 0/3: Analyzing source PDF structure...")
        
        # Get source structure (for dynamic layout detection)
        source_structure = analyze_source_pdf_structure(pdf_text)
        st.session_state['source_structure'] = source_structure
        
        # Only capture exact structure if experimental mode is enabled
        if st.session_state.get('use_exact_structure', False):
            st.info("🧪 Experimental: Capturing exact structure...")
            exact_structure = capture_exact_structure(pdf_text, images)
            st.session_state['exact_structure'] = exact_structure
            
            if st.session_state.get('debug_mode', False):
                with st.expander("🔍 Exact Structure Captured (Experimental)"):
                    st.json({
                        'total_elements': len(exact_structure['elements']),
                        'metadata': exact_structure['metadata'],
                        'first_5_elements': exact_structure['elements'][:5] if exact_structure['elements'] else []
                    })
        
        if st.session_state.get('debug_mode', False):
            with st.expander("🔍 Source PDF Structure Detected"):
                st.json(source_structure)
        
        # STEP 1: Use custom vision model for image analysis
        st.info("🔍 Step 1/3: Analyzing images with custom vision model...")
        
        # Enhanced vision analysis: Extract more technical details from any datasheet type
        vision_messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": """Analyze these technical datasheet images in detail. For EACH image:

1. **Image Type:** Classify as product photo, mechanical drawing, electrical diagram, pinout, graph/chart, compliance logos, block diagram, or other.

2. **Technical Details:** Extract ALL visible specifications, dimensions, measurements, tolerances, part numbers, labels, and text.

3. **Specific Extractions:**
   - For drawings: dimensions with units and tolerances (e.g., "278.8 ±0.5 mm")
   - For diagrams: connector types, pin numbers, signal names, part numbers
   - For graphs: axes, data points, test conditions
   - For logos: certification names and standard numbers
   - For photos: physical features, connectors, indicators

4. **Placement Suggestion:** Where this image should appear in the target datasheet.

Number your analysis clearly (Image 1:, Image 2:, etc.) and be thorough - extract every visible detail."""
                    }
                ]
            }
        ]
        
        # Add images to OpenAI vision request (base64 encoded)
        import base64
        for i, img in enumerate(images):
            # Convert image to base64
            base64_image = base64.b64encode(img['data']).decode('utf-8')
            
            vision_messages[0]["content"].append({
                "type": "text",
                "text": f"\n--- IMAGE {i+1}: {img['filename']} ---"
            })
            
            vision_messages[0]["content"].append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{base64_image}",
                    "detail": "high"
                }
            })
        
        # Get vision analysis from OpenAI GPT-4 Vision
        vision_response = openai_client.chat.completions.create(
            model="gpt-4o",  # GPT-4 Omni with vision capabilities
            messages=vision_messages,
            max_tokens=2000
        )
        
        image_analysis = vision_response.choices[0].message.content
        
        if st.session_state.get('debug_mode', False):
            st.success(f"✅ Model Analysis Complete ({len(image_analysis)} chars)")
            with st.expander("🔍 View Image Analysis"):
                st.text(image_analysis)
        
        # STEP 2: Use custom model for text generation
        st.info("✍️ Step 2/3: Generating datasheet content with custom model...")
        
        # Optional: Try to detect and calculate intelligent scaling
        scaling_info = ""
        try:
            # Try to extract numbers from model names for intelligent scaling
            source_nums = re.findall(r'\d+', pdf_text[:1000])
            target_nums = re.findall(r'\d+', user_input)
            
            if source_nums and target_nums:
                # Use first significant number as likely power rating
                src_power = int(source_nums[0]) if source_nums else None
                tgt_power = int(target_nums[0]) if target_nums else None
                
                if src_power and tgt_power and src_power > 0 and abs(tgt_power - src_power) > 10:
                    scale_factor = tgt_power / src_power
                    scaling_info = f"""
**INTELLIGENT SCALING DETECTED:**
Source appears to be ~{src_power}W, Target ~{tgt_power}W (scale factor: {scale_factor:.2f}x)

When scaling specifications:
- Power/Current values: scale proportionally ({scale_factor:.2f}x)
- Voltage values: typically stay the same
- Dimensions: scale moderately (smaller factor than power)
- Efficiency/Temperature: typically stay the same

Use your judgment - only scale where it makes technical sense."""
        except:
            pass  # Scaling is optional, continue without it
        
        # Build structure-specific instructions
        if source_structure['layout_type'] == 'at_a_glance':
            structure_instructions = f"""
**CRITICAL - SOURCE LAYOUT DETECTED: AT A GLANCE (Two-Column Page 1)**
The source PDF uses a two-column page 1 design with an "AT A GLANCE" sidebar box.

Page 1 sections detected: {', '.join(source_structure['page1_sections']) if source_structure['page1_sections'] else 'Product description'}

YOU MUST PRESERVE THIS EXACT STRUCTURE:
• Page 1 Left Column: Product description and first section (usually SPECIAL FEATURES or KEY FEATURES)
• Page 1 Right Column: AT A GLANCE box with key specs
• Subsequent Pages: Full-width tables and detailed specifications

Section order from source: {' → '.join(source_structure['section_order'][:5]) if source_structure['section_order'] else 'Standard order'}
**Follow this EXACT section order!**"""
        elif source_structure['layout_type'] == 'inline':
            structure_instructions = f"""
**CRITICAL - SOURCE LAYOUT DETECTED: DATA SHEET (Two-Column Page 1)**
The source PDF uses a "DATA SHEET" specs box (similar to AT A GLANCE but with different styling).

Page 1 sections detected: {', '.join(source_structure['page1_sections']) if source_structure['page1_sections'] else 'Product description'}

YOU MUST PRESERVE THIS EXACT STRUCTURE:
• Page 1 Left Column: Product description and first section (usually SPECIAL FEATURES or KEY FEATURES)
• Page 1 Right Column: DATA SHEET box will be auto-generated with key specs
• DO NOT include specs (Total Power, Input Voltage, # of Outputs) inline in the text - they will appear in the DATA SHEET box!
• Subsequent Pages: Full-width tables and detailed specifications

Section order from source: {' → '.join(source_structure['section_order'][:5]) if source_structure['section_order'] else 'Standard order'}
**Follow this EXACT section order!**"""
        else:
            structure_instructions = f"""
**SOURCE LAYOUT DETECTED: STANDARD FORMAT**

Page 1 sections detected: {', '.join(source_structure['page1_sections']) if source_structure['page1_sections'] else 'Standard intro'}

Section order from source: {' → '.join(source_structure['section_order'][:5]) if source_structure['section_order'] else 'Standard order'}
**Follow this EXACT section order from the source!**"""

        # Image placement guidance
        if source_structure['has_images_early']:
            image_placement = "The source PDF has images on page 1. Place images in the SAME positions as source."
        else:
            image_placement = "The source PDF has images after initial content. Place images AFTER description/features sections."

        # Prepare comprehensive prompt for Gemini
        gemini_prompt = f"""You are an expert technical documentation specialist with experience in power supply datasheets. You follow IEEE and IEC documentation standards. You are METICULOUS about accuracy - you extract exact specifications from source material without modification or invention. You preserve document structure precisely. You NEVER make up data.

{MULTIMODAL_SYSTEM_PROMPT}

--- SOURCE PDF TEXT ---
```
{pdf_text}
```

--- TARGET MODEL ---
{user_input}
{scaling_info}

{structure_instructions}

--- IMAGE PLACEMENT ---
{image_placement}

--- IMAGE ANALYSIS (from GPT-4 Vision) ---
{image_analysis}

--- IMAGES INFO (PAGE-AWARE!) ---
The source PDF contains {len(images)} images. Each image is tagged with its source page:
{chr(10).join([f"- {img['filename']} → PAGE {img.get('source_page', '?')}" for img in images])}

**🎯 CRITICAL: IMAGES MUST STAY ON THEIR ORIGINAL PAGES!**
The text above has "--- PAGE BREAK ---" markers. When you see a page break, you MUST place images that came from that page BEFORE the break!

Example:
- If Image 1 came from PAGE 1, place it before the first "--- PAGE BREAK ---"
- If Image 5 came from PAGE 3, place it after the 2nd page break but before the 3rd

Based on the vision analysis above, you know what each image contains. Use this knowledge to:
1. Place [IMAGE: filename, caption: "..."] on the SAME PAGE number as source!
2. Reference image content in your descriptions when relevant
3. Ensure captions accurately describe what's shown in each image

--- CRITICAL STRUCTURE PRESERVATION RULES ---
**MOST IMPORTANT:** Replicate the source PDF's structure EXACTLY!

1. **SECTION ORDER**: Use the EXACT section order from source (shown above). Don't rearrange!
2. **PAGE 1 CONTENT**: Match what's on source page 1 (shown above). Don't add extra sections to page 1!
3. **IMAGE POSITIONS**: Place images at SAME relative positions as source
4. **TABLE PLACEMENT**: Keep tables in SAME sections as source
5. **SECTION NAMES**: Use EXACT section names from source (e.g., "SPECIAL FEATURES" vs "KEY FEATURES")

--- QUALITY GUIDELINES ---
• Extract exact specifications from source - don't invent values
• Format ALL tables properly with markdown (| column | column |)
• Include units for all measurements (V, A, W, mm, °C, %, etc.)
• Keep tolerances (±) where specified  
• Reference compliance/safety standards found in source
• Maintain professional technical documentation standards
• **GENERATE ALL CONTENT** - Don't skip or summarize sections!

--- INSTRUCTIONS ---
Generate the **COMPLETE AND FULL** markdown datasheet for {user_input}. 

**⚠️ CRITICAL REQUIREMENTS:**
1. Include EVERY section from the source - no skipping!
2. Include ALL specifications, ALL tables, ALL technical details
3. Follow the source structure EXACTLY as detected above
4. Generate COMPLETE content - this is a production document!
5. If you're running out of space, prioritize completeness over verbosity
6. **DO NOT STOP EARLY** - Generate until ALL sections are complete!

**Remember:** This will be used in production for 1000+ PDFs. Completeness is CRITICAL!"""
        
        # Call Gemini Pro API with MAXIMUM output tokens
        gemini_response = gemini_model.generate_content(
            gemini_prompt,
            generation_config={
                'temperature': 0.1,  # Very low for maximum consistency
                'top_p': 0.95,
                'top_k': 40,
                'max_output_tokens': 8192,  # Maximum for Gemini Pro 1.5
            },
            safety_settings={
                'HARM_CATEGORY_HARASSMENT': 'BLOCK_NONE',
                'HARM_CATEGORY_HATE_SPEECH': 'BLOCK_NONE',
                'HARM_CATEGORY_SEXUALLY_EXPLICIT': 'BLOCK_NONE',
                'HARM_CATEGORY_DANGEROUS_CONTENT': 'BLOCK_NONE',
            }
        )
        final_content = gemini_response.text
        
        # Check if generation was complete
        source_sections = source_structure.get('section_order', [])
        generated_sections = [line for line in final_content.split('\n') if line.startswith('##')]
        
        completeness_ratio = len(generated_sections) / max(1, len(source_sections))
        content_ratio = len(final_content) / max(1, len(pdf_text))
        
        # Show status
        st.success(f"✅ Content Generation Complete ({len(final_content):,} chars)")
        
        # Warn if content seems incomplete
        if completeness_ratio < 0.7:
            st.warning(f"⚠️ Warning: Only {len(generated_sections)}/{len(source_sections)} sections detected. Content may be incomplete!")
        
        if content_ratio < 0.6:
            st.warning(f"⚠️ Warning: Generated {int(content_ratio*100)}% of source length. Some content may be missing!")
            st.info("💡 TIP: Try regenerating or check if Gemini API has rate limits")
        
        if st.session_state.get('debug_mode', False):
            with st.expander("📊 Generation Stats"):
                st.write(f"**Sections:** {len(generated_sections)}/{len(source_sections)} ({int(completeness_ratio*100)}%)")
                st.write(f"**Content Length:** {len(final_content):,} / {len(pdf_text):,} chars ({int(content_ratio*100)}%)")
                st.write(f"**Images Referenced:** {final_content.count('[IMAGE:')}/{len(images)}")
                if scaling_info:
                    st.write("**Scaling:** Detected")
        
        # Store source structure for PDF building
        st.session_state['source_structure'] = source_structure
        
        return final_content
        
    except Exception as e:
        st.error(f"Failed to generate multimodal content: {e}")
        import traceback
        st.code(traceback.format_exc())
        return None

def extract_initial_captions(markdown_text, images):
    captions = {}
    for img in images:
        pattern = re.compile(rf'\[IMAGE:\s*{re.escape(img["filename"])},\s*caption:\s*"(.*?)"\]')
        match = pattern.search(markdown_text)
        if match:
            captions[img['filename']] = match.group(1)
        else:
            captions[img['filename']] = "Default caption"
    return captions

def extract_power_rating_from_model(model_name):
    """Extract power rating from model name (e.g., LCM900 -> 900)"""
    match = re.search(r'(\d+)', model_name)
    if match:
        return match.group(1)
    return "300"

# --- ADVANCED ENERGY THEME STYLING ---
st.markdown("""
<style>
/* Main app styling - Advanced Energy colors (subdued) */
.main {
    background: linear-gradient(135deg, #fafafa 0%, #f5f5f5 100%);
}

/* Custom header styling - White with orange accents */
.app-header {
    background: white;
    padding: 2rem 3rem;
    border-radius: 15px;
    margin-bottom: 2rem;
    box-shadow: 0 8px 32px rgba(0,0,0,0.1);
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: relative;
    overflow: hidden;
}

/* Orange accent bars on sides */
.app-header::before {
    content: '';
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 8px;
    background: linear-gradient(180deg, #E85D25 0%, #F07C3C 100%);
}

.app-header::after {
    content: '';
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    width: 8px;
    background: linear-gradient(180deg, #E85D25 0%, #F07C3C 100%);
}

.app-header-text {
    text-align: center;
    flex: 1;
}

.app-header h1 {
    margin: 0;
    font-size: 2.5rem;
    font-weight: 700;
    color: #2d3748;
}

.app-header p {
    margin: 0.5rem 0 0 0;
    font-size: 1.1rem;
    color: #718096;
}

.app-header-logo {
    max-height: 120px;
    width: auto;
    margin-right: 3rem;
    flex-shrink: 0;
}

.app-header-spacer {
    max-height: 120px;
    width: auto;
    margin-left: 3rem;
    flex-shrink: 0;
    /* Invisible spacer same size as logo to center the text */
    min-width: 120px;
    visibility: hidden;
}

/* Step cards - Advanced Energy branding (subdued) */
.step-card {
    background: white;
    padding: 1.5rem;
    border-radius: 12px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.08);
    margin: 1rem 0;
    border-left: 5px solid #E85D25;
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.step-card:hover {
    transform: translateY(-5px);
    box-shadow: 0 8px 24px rgba(232, 93, 37, 0.15);
}

.step-number {
    display: inline-block;
    background: linear-gradient(135deg, #E85D25 0%, #F07C3C 100%);
    color: white;
    width: 40px;
    height: 40px;
    border-radius: 50%;
    text-align: center;
    line-height: 40px;
    font-weight: bold;
    font-size: 1.2rem;
    margin-right: 1rem;
    box-shadow: 0 4px 12px rgba(232, 93, 37, 0.3);
}

.step-title {
    color: #2d3748;
    font-size: 1.5rem;
    font-weight: 600;
    margin: 0;
}

.step-description {
    color: #718096;
    font-size: 0.95rem;
    margin: 0.5rem 0 0 3.5rem;
}

/* Success/Info boxes */
.success-box {
    background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
    color: white;
    padding: 1rem 1.5rem;
    border-radius: 10px;
    margin: 1rem 0;
    box-shadow: 0 4px 12px rgba(17, 153, 142, 0.3);
}

.info-box {
    background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
    color: white;
    padding: 1rem 1.5rem;
    border-radius: 10px;
    margin: 1rem 0;
    box-shadow: 0 4px 12px rgba(79, 172, 254, 0.3);
}

.warning-box {
    background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
    color: white;
    padding: 1rem 1.5rem;
    border-radius: 10px;
    margin: 1rem 0;
    box-shadow: 0 4px 12px rgba(250, 112, 154, 0.3);
}

/* Stat boxes */
.stat-box {
    background: white;
    padding: 1.5rem;
    border-radius: 12px;
    text-align: center;
    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    border-top: 4px solid #667eea;
}

.stat-number {
    font-size: 2.5rem;
    font-weight: bold;
    color: #E85D25;
    margin: 0;
}

.stat-label {
    color: #718096;
    font-size: 0.9rem;
    margin: 0.5rem 0 0 0;
}

/* Sidebar styling - White with orange accents */
.css-1d391kg, [data-testid="stSidebar"] {
    background: white !important;
    position: relative;
}

/* Orange accent bars on sidebar sides */
.css-1d391kg::before, [data-testid="stSidebar"]::before {
    content: '';
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 6px;
    background: linear-gradient(180deg, #E85D25 0%, #F07C3C 100%);
    z-index: 999;
}

.css-1d391kg::after, [data-testid="stSidebar"]::after {
    content: '';
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    width: 6px;
    background: linear-gradient(180deg, #E85D25 0%, #F07C3C 100%);
    z-index: 999;
}

/* Sidebar text color - dark on white */
.css-1d391kg .element-container, [data-testid="stSidebar"] .element-container {
    color: #2d3748 !important;
}

/* Sidebar headers with orange color */
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #E85D25 !important;
}

/* Sidebar markdown text */
[data-testid="stSidebar"] .stMarkdown {
    color: #2d3748 !important;
}

/* Button enhancements */
.stButton > button {
    border-radius: 10px;
    font-weight: 600;
    transition: all 0.3s ease;
    border: none;
}

.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(232, 93, 37, 0.25);
}

/* Progress bar - Advanced Energy Orange (subdued) */
.stProgress > div > div {
    background: linear-gradient(90deg, #E85D25 0%, #F07C3C 100%);
}

/* File uploader - Advanced Energy Orange (subdued) */
.stFileUploader {
    background: white;
    padding: 2rem;
    border-radius: 12px;
    border: 2px dashed #E85D25;
}

/* Tabs - Advanced Energy branding (subdued) */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 10px 10px 0 0;
    padding: 12px 24px;
    background: white;
    border: 2px solid #e2e8f0;
}

.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #E85D25 0%, #F07C3C 100%);
    color: white !important;
}

/* Metric styling */
.stMetric {
    background: white;
    padding: 1rem;
    border-radius: 10px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}
</style>
""", unsafe_allow_html=True)

# --- STREAMLIT UI (BASIC/DARK THEME COMPATIBLE) ---
with st.sidebar:
    st.markdown("## ⚙️ Controls")
    
    # COMMENTED OUT: Generation Method, Image Placement, and PDF Building options
    # These settings are now hidden from the UI and use default values
    
    # # NEW: Iterative Quality-Gated Generation
    # st.markdown("### 🎯 Generation Method")
    # use_iterative_quality_check = st.checkbox(
    #     "✨ NEW: Iterative Page-by-Page with Quality Gates", 
    #     value=False,
    #     help="🎯 Your approach: Analyze → Generate → Compare → Retry until 90% match. Self-correcting!"
    # )
    use_iterative_quality_check = False  # Default: FAST standard generation
    st.session_state['use_iterative_quality_check'] = use_iterative_quality_check
    st.session_state['quality_threshold'] = 90
    st.session_state['max_retries'] = 1
    
    # if use_iterative_quality_check:
    #     st.warning("⚠️ Using iterative (SLOW - 5+ min for 7 pages)")
    #     st.info("💡 TIP: Uncheck this for 10x faster generation!")
    #     quality_threshold = st.slider("Quality Threshold (%)", 70, 100, 90, 5)
    #     max_retries = st.slider("Max Retries per Page", 1, 5, 1)
    #     st.session_state['quality_threshold'] = quality_threshold
    #     st.session_state['max_retries'] = max_retries
    # else:
    #     st.success("✅ Using FAST standard generation")
    
    # # Image Placement Method
    # st.markdown("### 🖼️ Image Placement Method")
    # use_ai_image_placement = st.checkbox(
    #     "🧠 AI-Powered Image Placement", 
    #     value=True,
    #     help="🎯 Uses OpenAI Vision to analyze PDF and place images in correct sections/topics"
    # )
    use_ai_image_placement = True  # Default: AI-powered placement
    st.session_state['use_ai_image_placement'] = use_ai_image_placement
    
    # if use_ai_image_placement:
    #     st.info("🧠 AI will analyze PDF structure and place images under correct topics")
    # else:
    #     st.info("📊 Simple even distribution across pages")
    
    # # PDF Building Method
    # st.markdown("### 📄 PDF Building Method")
    # use_exact_structure = st.checkbox(
    #     "🧪 EXPERIMENTAL: Use Exact Structure Positioning", 
    #     value=False,
    #     help="⚠️ EXPERIMENTAL: Captures structure from source. May cause issues. Use legacy builder instead."
    # )
    use_exact_structure = False  # Default: PROVEN complex builder
    st.session_state['use_exact_structure'] = use_exact_structure
    
    # if use_exact_structure:
    #     st.warning("⚠️ Using EXPERIMENTAL exact structure (may cause issues)")
    # else:
    #     st.success("✅ Using PROVEN complex builder")
    
    st.markdown("### 🖼️ Image Filters")
    min_width = st.slider("Min Image Width (px)", 50, 500, 50)
    min_height = st.slider("Min Image Height (px)", 50, 500, 50)
    min_kb = st.slider("Min File Size (KB)", 0, 100, 0)
    
    # PDF Branding Settings
    with st.expander("🏢 PDF Branding", expanded=False):
        if 'branding_settings' not in st.session_state:
            st.session_state.branding_settings = {
                'product_series': 'ARTESYN',
                'company_name': 'Advanced Energy Industries, Inc.'
            }
        st.session_state.branding_settings['product_series'] = st.text_input(
            "Product Series", 
            value=st.session_state.branding_settings['product_series']
        )
        st.session_state.branding_settings['company_name'] = st.text_input(
            "Company Name", 
            value=st.session_state.branding_settings['company_name']
        )
    
    # Header Image Selection
    if 'extracted_images' in st.session_state and st.session_state.extracted_images:
        with st.expander("🖼️ Header Image Selection", expanded=False):
            st.info("Choose which image to display in the PDF header")
            
            if 'header_image_index' not in st.session_state:
                st.session_state.header_image_index = 0
            
            # Create image selection
            image_options = [f"Image {i+1}: {img['filename']}" for i, img in enumerate(st.session_state.extracted_images)]
            selected_index = st.selectbox(
                "Select header image:",
                range(len(image_options)),
                format_func=lambda x: image_options[x],
                index=st.session_state.header_image_index
            )
            st.session_state.header_image_index = selected_index
            
            # Show preview of selected image
            if st.session_state.extracted_images:
                selected_img = st.session_state.extracted_images[selected_index]
                st.image(selected_img['data'], width=200, caption=f"Selected: {selected_img['filename']}")
    
    if st.button("🔄 Clear & Reset", use_container_width=True):
        for key in list(st.session_state.keys()): 
            del st.session_state[key]
        st.rerun()

if 'pdf_text' not in st.session_state:
    # Step 1 Card
    st.markdown("""
    <div class="step-card">
        <span class="step-number">1</span>
        <h2 class="step-title">📤 Upload Reference PDF</h2>
        <p class="step-description">Upload any product datasheet as a reference. The system will analyze its structure, text, and images.</p>
    </div>
    """, unsafe_allow_html=True)
    
    uploaded_file = st.file_uploader("Choose a PDF file", type=["pdf"], help="Upload a datasheet PDF to use as reference")
    if uploaded_file:
        with st.spinner("Analyzing reference PDF..."):
            file_bytes = uploaded_file.getvalue()
            uploaded_file_obj = io.BytesIO(file_bytes)
            
            # Check if using iterative quality-gated approach
            use_iterative = st.session_state.get('use_iterative_quality_check', False)
            
            if use_iterative:
                st.info("🎯 Using ITERATIVE QUALITY-GATED approach...")
                st.info("📋 Step 1: Extracting pages and analyzing structure...")
                
                # For now, just extract pages and images (analysis phase only)
                # Full generation will happen when user clicks "Generate AI Content"
                result = generate_pdf_with_iterative_quality_check(
                    uploaded_file_obj,
                    None,  # No model name yet - will be provided during generation
                    (min_width, min_height),
                    min_kb,
                    quality_threshold=st.session_state.get('quality_threshold', 90),
                    max_retries=st.session_state.get('max_retries', 3)
                )
                
                if result:
                    # Store the iterative results
                    st.session_state.iterative_results = result
                    st.session_state.uploaded_file_content = io.BytesIO(file_bytes)
                    st.session_state.uploaded_filename = uploaded_file.name
                    
                    # For compatibility, create a simple text version
                    text_parts = []
                    for page in result['pages_data']:
                        text_parts.append(page['text'])
                        text_parts.append("\n--- PAGE BREAK ---\n")
                    
                    st.session_state.pdf_text = '\n'.join(text_parts)
                    st.session_state.extracted_images = result['all_images']
                    
                    # AUTO-SET markdown content from iterative generation!
                    if result.get('final_markdown'):
                        st.session_state.markdown_content = result['final_markdown']
                        st.info(f"✨ Content auto-generated! Quality: {result.get('avg_quality_score', 0):.1f}%")
                    
                    st.success(f"✅ Iterative analysis complete: {len(result['pages_data'])} pages analyzed")
                else:
                    st.error("❌ Iterative analysis failed")
                    st.stop()
            else:
                # Choose extraction method based on user preference
                if st.session_state.get('use_ai_image_placement', True):
                    # Use AI-POWERED extraction with OpenAI Vision analysis
                    text_with_placeholders, extracted_images = extract_text_and_images_with_AI_ANALYSIS(
                        uploaded_file_obj, 
                        (min_width, min_height), 
                        min_kb
                    )
                else:
                    # Use simple distribution
                    text_with_placeholders, extracted_images = extract_text_and_images_with_positions_OLD(
                        uploaded_file_obj, 
                        (min_width, min_height), 
                        min_kb
                    )
                
                st.session_state.uploaded_file_content = io.BytesIO(file_bytes)
                st.session_state.uploaded_filename = uploaded_file.name
                st.session_state.pdf_text = text_with_placeholders
                st.session_state.extracted_images = extracted_images
            
            # Automatically exclude blue geometric "Advanced Energy Logo" images
            if 'excluded_images' not in st.session_state:
                st.session_state.excluded_images = set()
            
            # Look for blue geometric logo images to auto-exclude
            for img in st.session_state.extracted_images:
                # Check if this might be the blue geometric logo
                # Usually large images with blue content
                if len(img['data']) > 20000:  # Large images are likely logos
                    try:
                        # Try to analyze the image to see if it's blue geometric
                        from PIL import Image
                        pil_image = Image.open(io.BytesIO(img['data']))
                        
                        # Convert to RGB if needed
                        if pil_image.mode != 'RGB':
                            pil_image = pil_image.convert('RGB')
                        
                        # Sample some pixels to check for blue dominance
                        width, height = pil_image.size
                        sample_points = [
                            (width//4, height//4),
                            (width//2, height//2),
                            (3*width//4, 3*height//4),
                            (width//4, 3*height//4),
                            (3*width//4, height//4)
                        ]
                        
                        blue_pixels = 0
                        total_pixels = len(sample_points)
                        
                        for x, y in sample_points:
                            if x < width and y < height:
                                r, g, b = pil_image.getpixel((x, y))
                                # Check if pixel is blue-dominant
                                if b > r and b > g and b > 100:  # Blue is dominant and bright
                                    blue_pixels += 1
                        
                        # If most sampled pixels are blue, likely the logo
                        if blue_pixels >= total_pixels * 0.6:  # 60% blue pixels
                            st.session_state.excluded_images.add(img['filename'])
                            st.info(f"🔵 Auto-excluded blue geometric logo: {img['filename']}")
                            
                    except Exception:
                        # If image analysis fails, skip auto-exclusion
                        pass
            
            # Debug: Show image extraction results (hidden from user)
            if st.session_state.extracted_images:
                st.success(f"✅ Successfully extracted {len(st.session_state.extracted_images)} images from PDF")
                for i, img in enumerate(st.session_state.extracted_images):
                    st.write(f"Image {i+1}: {img['filename']} ({len(img['data'])} bytes)")
            
            st.rerun()

if 'pdf_text' in st.session_state and 'uploaded_filename' in st.session_state:
    # Success notification
    st.markdown(f"""
    <div class="success-box">
        <strong>✅ PDF Analyzed Successfully!</strong><br>
        Reference: <strong>{st.session_state.uploaded_filename}</strong><br>
        Extracted {len(st.session_state.extracted_images)} images ready for processing
    </div>
    """, unsafe_allow_html=True)
    
    # Check AT A GLANCE detection status (hidden from user)
    if st.session_state.pdf_text:
        # Create a temporary instance to check for AT A GLANCE
        temp_doc = LCMStylePDFBuilder(
            io.BytesIO(),  # Dummy buffer
            source_text=st.session_state.pdf_text
        )
        has_at_a_glance = temp_doc.has_at_a_glance_section()
    
    # Step 2 Card
    st.markdown("""
    <div class="step-card">
        <span class="step-number">2</span>
        <h2 class="step-title">⚙️ Generate Content</h2>
        <p class="step-description">Enter your target product name and the system will create a perfectly formatted datasheet.</p>
    </div>
    """, unsafe_allow_html=True)
    
    user_input = st.text_input("Target Product Model Name", placeholder="e.g., LCM900", key="user_input", help="Enter the model name for the new datasheet")

    if st.button("⚡ Generate Content", use_container_width=True, type="primary"):
        if not user_input:
            st.warning("Please enter a target product model name.")
        else:
            # Check if using iterative quality-gated approach
            use_iterative = st.session_state.get('use_iterative_quality_check', False)
            
            if use_iterative and 'iterative_results' in st.session_state:
                # Use iterative generation with quality gates
                st.info("🎯 Using ITERATIVE QUALITY-GATED generation...")
                
                # Re-run iterative function with target model name for full generation
                result = generate_pdf_with_iterative_quality_check(
                    st.session_state.uploaded_file_content,
                    user_input,  # Now we have the model name!
                    (min_width, min_height),
                    min_kb,
                    quality_threshold=st.session_state.get('quality_threshold', 90),
                    max_retries=st.session_state.get('max_retries', 3)
                )
                
                if result and result.get('final_markdown'):
                    st.session_state.markdown_content = result['final_markdown']
                    st.success(f"✅ Iterative generation complete! Quality: {result.get('avg_quality_score', 0):.1f}%")
                    st.rerun()
                else:
                    st.error("❌ Iterative generation failed")
            else:
                # Standard generation
                with st.status("Generating datasheet content...", expanded=True) as status:
                    status.write("1. Text and images already extracted with position info...")
                    status.write(f"   - Found {len(st.session_state.extracted_images)} images at specific positions.")
                    
                    status.write("2. Processing content and images to generate new datasheet...")
                    # Images are already in session_state from the initial extraction
                    llm_response = generate_multimodal_datasheet(
                        user_input, 
                        st.session_state.pdf_text,  # This now has placeholders
                        st.session_state.extracted_images
                    )
                    
                    if llm_response:
                        st.session_state.markdown_content = llm_response
                        status.update(label="✅ AI Content Generated!", state="complete", expanded=False)
                        st.rerun()
                    else:
                        status.update(label="❌ AI content generation failed.", state="error", expanded=True)
    
    # Add image positioning workflow after content generation
    if 'markdown_content' in st.session_state:
        add_image_positioning_workflow()

    # Only show "Edit & Review" step if we're in STANDARD mode (not manual positioning)
    if 'markdown_content' in st.session_state and st.session_state.get('workflow_mode', 'standard') == 'standard':
        st.divider()
        
        # Step 3 Card (Edit & Review)
        st.markdown("""
        <div class="step-card">
            <span class="step-number">3</span>
            <h2 class="step-title">✏️ Edit & Review Content</h2>
            <p class="step-description">Fine-tune the generated content, captions, and image selections before building the final PDF.</p>
        </div>
        """, unsafe_allow_html=True)
        
        tab1, tab2 = st.tabs(["📝 Text Editor", "🖼️ Image Caption Editor"])

        with tab1:
            st.subheader("Edit Datasheet Markdown")
            st.info("You can directly edit the AI-generated markdown below. Support for **bold**, *italic*, and [color:#FF0000]text[/color] inline styling.")
            edited_markdown = st.text_area("Markdown Content", value=st.session_state.markdown_content, height=600, label_visibility="collapsed")
            
            # Add preview expander to help debug formatting
            with st.expander("📋 Preview Extracted Sections"):
                lines = edited_markdown.split('\n')
                headers = [line for line in lines if line.startswith('##')]
                tables = [i for i, line in enumerate(lines) if line.strip().startswith('|')]
                st.write(f"**Found {len(headers)} headers:**")
                for h in headers[:10]:  # Show first 10
                    st.code(h)
                st.write(f"**Found {len(tables)} table lines**")
                if tables:
                    st.write("First table preview:")
                    table_start = tables[0]
                    table_preview = '\n'.join(lines[table_start:min(table_start+10, len(lines))])
                    st.code(table_preview)
        
        with tab2:
            st.subheader("Edit Image Captions")
            st.info("Write a custom caption for each image that will appear in the final PDF. Use the checkbox to exclude images you don't want.")
            
            # Initialize captions if they don't exist
            if 'edited_captions' not in st.session_state:
                st.session_state.edited_captions = extract_initial_captions(st.session_state.markdown_content, st.session_state.extracted_images)
            
            # Initialize excluded images set if it doesn't exist
            if 'excluded_images' not in st.session_state:
                st.session_state.excluded_images = set()

            for img in st.session_state.extracted_images:
                col1, col2 = st.columns([1, 4])
                
                with col1:
                    st.image(img['data'], width=150)
                
                with col2:
                    # Checkbox to exclude image
                    is_excluded = st.checkbox(
                        f"❌ Exclude `{img['filename']}` from PDF",
                        value=img['filename'] in st.session_state.excluded_images,
                        key=f"exclude_{img['filename']}"
                    )
                    
                    # Update excluded images set
                    if is_excluded:
                        st.session_state.excluded_images.add(img['filename'])
                    else:
                        st.session_state.excluded_images.discard(img['filename'])
                    
                    # Caption input (disabled if excluded)
                    st.session_state.edited_captions[img['filename']] = st.text_input(
                        f"Caption for `{img['filename']}`", 
                        value=st.session_state.edited_captions.get(img['filename'], "Default caption"),
                        key=f"caption_{img['filename']}",
                        disabled=is_excluded,
                        help="Caption is disabled when image is excluded"
                    )
                    
                    # Image label annotations (collapsed by default, disabled if excluded)
                    with st.expander(f"🏷️ Add Labels to {img['filename']}", expanded=False):
                        if not is_excluded:
                            label_json = st.text_area(
                                f"Labels JSON (optional)", 
                                value=json.dumps(st.session_state.get(f"labels_{img['filename']}", []), indent=2),
                                key=f"json_{img['filename']}",
                                height=150,
                                help="Enter JSON array of labels, e.g. [{'text': 'Label1', 'x_pct': 5, 'y_pct': 5, 'color': 'red'}, {'text': 'Label2', 'x_pct': 95, 'y_pct': 95, 'color': '#00FF00'}]. x_pct and y_pct are percentages from top-left (0-100)."
                            )
                            try:
                                parsed_labels = json.loads(label_json) if label_json.strip() else []
                                st.session_state[f"labels_{img['filename']}"] = parsed_labels
                            except json.JSONDecodeError:
                                st.warning(f"Invalid JSON for labels in {img['filename']}. Skipping.")
                        else:
                            st.info("Image is excluded - labels not available")
                
                st.divider()
            
            # Show summary
            excluded_count = len(st.session_state.excluded_images)
            total_count = len(st.session_state.extracted_images)
            if excluded_count > 0:
                st.warning(f"⚠️ {excluded_count} out of {total_count} images will be excluded from the PDF")
            else:
                st.success(f"✅ All {total_count} images will be included in the PDF")

        # Step 4 - Build PDF - Only show in STANDARD mode
        st.divider()
        
        # Step 4 Card
        st.markdown("""
        <div class="step-card">
            <span class="step-number">4</span>
            <h2 class="step-title">🎨 Build Final PDF</h2>
            <p class="step-description">Generate your professional, branded datasheet with all customizations applied.</p>
        </div>
        """, unsafe_allow_html=True)
        
        if st.button("🎨 Build Final PDF", use_container_width=True, type="primary"):
            with tempfile.TemporaryDirectory() as temp_dir:
                with st.spinner("Building final PDF document..."):
                    target_model = user_input.strip().upper()
                    pdf_buffer = io.BytesIO()
                    
                    # Extract power rating from model name
                    power_rating = extract_power_rating_from_model(target_model)
                    
                    # Prepare image labels dict
                    image_labels = {img['filename']: st.session_state.get(f"labels_{img['filename']}", []) for img in st.session_state.extracted_images}
                    
                    # Get branding settings
                    branding = st.session_state.get('branding_settings', {
                        'product_series': 'ARTESYN',
                        'company_name': 'Advanced Energy Industries, Inc.'
                    })
                    
                    # Check if we should use exact structure
                    use_exact = st.session_state.get('use_exact_structure', True)
                    
                    # Always use the complex builder (it has the styling/branding)
                    # But pass exact_structure if available
                    doc = LCMStylePDFBuilder(
                        pdf_buffer,
                        model_name=target_model,
                        power_rating=power_rating,
                        product_series=branding['product_series'],
                        company_name=branding['company_name'],
                        extracted_images=st.session_state.extracted_images,
                        pagesize=letter,
                        edited_captions=st.session_state.get('edited_captions', {}),
                        image_labels=image_labels,
                        excluded_images=st.session_state.get('excluded_images', set()),
                        source_text=st.session_state.get('pdf_text', ''),
                        header_image_index=st.session_state.get('header_image_index', 0),
                        source_structure=st.session_state.get('source_structure', {}),
                        exact_structure=st.session_state.get('exact_structure') if use_exact else None
                    )
                    
                    pdf_data = doc.build_pdf(edited_markdown, temp_dir)
                    
                    st.session_state.pdf_data = pdf_data
                    st.session_state.filename = f"{target_model.lower()}_datasheet.pdf"
                    
                    if use_exact and st.session_state.get('exact_structure'):
                        st.success("✅ PDF built with exact positioning + full styling/branding!")
                    else:
                        has_at_a_glance = doc.has_at_a_glance_section()
                        if has_at_a_glance:
                            st.success("✅ PDF built successfully with Advanced Energy datasheet format!")
                        else:
                            st.success("✅ PDF built successfully with single-column layout!")

    if 'pdf_data' in st.session_state:
        st.download_button(
            label=f"⬇️ Download {st.session_state.filename}", 
            data=st.session_state.pdf_data, 
            file_name=st.session_state.filename, 
            mime="application/pdf", 
            use_container_width=True
        )
