"""
Wizard-based Image Positioning Interface
Clean, step-by-step approach to image management
"""

import streamlit as st
from typing import Dict, List
from PIL import Image
import io
import re
import base64
import fitz  # PyMuPDF
import os
import json


def render_pdf_preview_panel(pdf_bytes: bytes = None, max_height: int = 600):
    """
    Render a scrollable PDF preview panel showing all pages of the original PDF.
    This helps users see the original PDF while placing images.
    """
    if pdf_bytes is None:
        return None
    
    try:
        # Check if we already have cached PDF pages
        cache_key = 'pdf_preview_pages'
        if cache_key in st.session_state:
            pdf_pages = st.session_state[cache_key]
        else:
            # Convert PDF to images
            pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
            pdf_pages = []
            
            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]
                # Render at 1.5x zoom for preview (balance between quality and size)
                pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                img_data = pix.tobytes("png")
                pdf_pages.append({
                    'page_num': page_num + 1,
                    'image_data': img_data,
                    'width': pix.width,
                    'height': pix.height
                })
            
            pdf_document.close()
            # Cache the pages
            st.session_state[cache_key] = pdf_pages
        
        # Render in a scrollable container
        with st.container():
            st.markdown("### 📄 Original PDF Preview")
            st.caption(f"Scroll to view all {len(pdf_pages)} pages")
            
            # Create a scrollable container using CSS
            st.markdown(f"""
            <style>
            .pdf-preview-container {{
                max-height: {max_height}px;
                overflow-y: auto;
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                padding: 10px;
                background: #f8f9fa;
            }}
            .pdf-page {{
                margin-bottom: 20px;
                border: 1px solid #cbd5e0;
                border-radius: 4px;
                padding: 10px;
                background: white;
            }}
            </style>
            """, unsafe_allow_html=True)
            
            # Render each page
            for page_info in pdf_pages:
                with st.container():
                    st.markdown(f"**Page {page_info['page_num']}**")
                    st.image(
                        page_info['image_data'],
                        use_container_width=True,
                        caption=f"Page {page_info['page_num']}"
                    )
                    st.divider()
        
        return pdf_pages
        
    except Exception as e:
        st.error(f"❌ Could not render PDF preview: {e}")
        return None


def analyze_images_with_openai_vision(sections: List[Dict], extracted_images: List[Dict], 
                                      pdf_bytes: bytes = None) -> Dict:
    """
    🧠 AI-POWERED IMAGE ANALYSIS:
    Uses OpenAI Vision to analyze the original PDF and match extracted images to sections/topics.
    
    Returns a mapping: {section_id: [relevant_image_indices]}
    """
    try:
        from openai import OpenAI
        
        # Get OpenAI client
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            st.warning("⚠️ OpenAI API key not found. Showing all images.")
            return {}
        
        openai_client = OpenAI(api_key=openai_api_key)
        
        # Check if we already have the mapping cached
        cache_key = 'ai_image_section_mapping'
        if cache_key in st.session_state and st.session_state.get('ai_image_analysis_done', False):
            return st.session_state[cache_key]
        
        st.info("🧠 Analyzing images with Custom Vision... This may take 30-60 seconds.")
        
        # Step 1: Convert PDF to images for analysis (first 5 pages)
        pdf_pages_base64 = []
        if pdf_bytes:
            try:
                pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
                analysis_pages = min(5, len(pdf_document))
                
                for page_num in range(analysis_pages):
                    page = pdf_document[page_num]
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom
                    img_data = pix.tobytes("png")
                    img_base64 = base64.b64encode(img_data).decode()
                    pdf_pages_base64.append(img_base64)
                
                pdf_document.close()
            except Exception as e:
                st.warning(f"⚠️ Could not convert PDF pages: {e}")
        
        # Step 2: Prepare extracted images for analysis
        extracted_images_base64 = []
        for idx, img in enumerate(extracted_images):
            img_base64 = base64.b64encode(img['data']).decode()
            extracted_images_base64.append({
                'index': idx,
                'filename': img.get('filename', f'image_{idx}.png'),
                'data': img_base64,
                'width': img.get('width', 0),
                'height': img.get('height', 0)
            })
        
        # Step 3: Prepare sections info
        sections_info = []
        for section in sections:
            section_id = section.get('id', '')
            # Normalize section ID for mapping
            section_id_str = f"section_{section_id}" if isinstance(section_id, int) else str(section_id)
            sections_info.append({
                'id': section_id_str,  # Use normalized ID
                'original_id': section_id,
                'title': section.get('title', ''),
                'content': section.get('content', '')[:500]  # First 500 chars
            })
        
        # Step 4: Build the prompt for OpenAI Vision
        vision_prompt = f"""
You are an expert at analyzing technical PDF datasheets and matching images to sections/topics.

I have:
- {len(sections)} sections/topics from the generated content
- {len(extracted_images)} extracted images from the original PDF

SECTIONS/TOPICS (use the 'id' field when mapping images):
{chr(10).join([f"{i+1}. ID: {s['id']} | Title: {s['title']} | Content: {s['content'][:200]}..." for i, s in enumerate(sections_info)])}

TASK:
1. Analyze the PDF pages (if provided) to understand the structure
2. Analyze each extracted image to understand what it shows
3. Match each image to the most relevant section/topic based on:
   - Image content (what the image shows)
   - Section topic (what the section discusses)
   - Context from the original PDF

Return your analysis as JSON in this format:
{{
    "image_mappings": [
        {{"image_index": 0, "section_id": "section_1", "relevance_score": 0.95, "reason": "Shows mechanical drawing matching section topic"}},
        {{"image_index": 1, "section_id": "section_2", "relevance_score": 0.88, "reason": "Shows connector pinout for specifications section"}},
        ...
    ]
}}

IMPORTANT:
- Only include images that are RELEVANT to a section (relevance_score > 0.7)
- An image can belong to multiple sections if it's relevant to both
- Be specific about why each image matches each section
"""

        # Step 5: Prepare images for OpenAI Vision
        vision_images = []
        
        # Add PDF pages (first 3 for context)
        for page_img in pdf_pages_base64[:3]:
            vision_images.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{page_img}",
                    "detail": "high"
                }
            })
        
        # Add extracted images (all of them)
        for img in extracted_images_base64:
            vision_images.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img['data']}",
                    "detail": "high"
                }
            })
        
        # Step 6: Call OpenAI Vision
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
            max_tokens=3000,
            temperature=0.1
        )
        
        # Step 7: Parse JSON response
        response_text = response.choices[0].message.content
        
        # Extract JSON from response (handle markdown code blocks)
        json_start = response_text.find('{')
        json_end = response_text.rfind('}') + 1
        
        if json_start >= 0 and json_end > json_start:
            json_text = response_text[json_start:json_end]
            result = json.loads(json_text)
            
            # Build section-to-images mapping
            section_image_map = {}
            for mapping in result.get('image_mappings', []):
                section_id = mapping.get('section_id')
                image_index = mapping.get('image_index')
                relevance = mapping.get('relevance_score', 0)
                
                # Only include if relevance > 0.7
                if relevance > 0.7 and section_id:
                    if section_id not in section_image_map:
                        section_image_map[section_id] = []
                    section_image_map[section_id].append({
                        'image_index': image_index,
                        'relevance': relevance,
                        'reason': mapping.get('reason', '')
                    })
            
            # Sort by relevance (highest first)
            for section_id in section_image_map:
                section_image_map[section_id].sort(key=lambda x: x['relevance'], reverse=True)
            
            # Cache the result
            st.session_state[cache_key] = section_image_map
            st.session_state['ai_image_analysis_done'] = True
            
            st.success(f"✅ AI Analysis Complete! Mapped {len([img for imgs in section_image_map.values() for img in imgs])} images to sections.")
            
            return section_image_map
        else:
            st.error("❌ Could not parse AI response")
            return {}
            
    except Exception as e:
        st.error(f"❌ AI Analysis failed: {e}")
        import traceback
        with st.expander("🐛 Error Details"):
            st.code(traceback.format_exc())
        return {}


def inject_uniform_image_css():
    """Inject CSS for uniform image boxes with hover effect"""
    st.markdown("""
    <style>
    /* Wizard styling - Advanced Energy Orange (subdued) */
    .wizard-header {
        background: linear-gradient(135deg, #E85D25 0%, #F07C3C 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 16px rgba(232, 93, 37, 0.25);
    }
    
    .wizard-header h3 {
        margin: 0;
        font-size: 1.8rem;
    }
    
    /* Uniform image container - Advanced Energy styling (subdued) */
    .uniform-img-container {
        position: relative;
        width: 100%;
        height: 200px;
        border: 3px solid #e2e8f0;
        border-radius: 12px;
        overflow: hidden;
        background: linear-gradient(135deg, #fafafa 0%, #ffffff 100%);
        transition: all 0.3s ease;
        margin-bottom: 10px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    }
    
    .uniform-img-container:hover {
        border-color: #E85D25;
        box-shadow: 0 6px 20px rgba(232, 93, 37, 0.25);
        transform: translateY(-3px);
    }
    
    /* Image inside container - object-fit to maintain aspect ratio */
    .uniform-img-container img {
        width: 100%;
        height: 100%;
        object-fit: contain;
        transition: transform 0.3s ease;
    }
    
    /* Hover overlay hint */
    .uniform-img-container:hover .hover-overlay {
        opacity: 1;
    }
    
    .hover-overlay {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0,0,0,0.6);
        opacity: 0;
        transition: opacity 0.3s ease;
        display: flex;
        align-items: center;
        justify-content: center;
        pointer-events: none;
    }
    
    .hover-overlay-text {
        color: white;
        font-size: 14px;
        font-weight: bold;
        text-align: center;
        text-shadow: 0 2px 4px rgba(0,0,0,0.5);
    }
    </style>
    """, unsafe_allow_html=True)


def render_uniform_image(img_data: bytes, img_id: str) -> None:
    """Render an image in a uniform container with popover to expand"""
    # Convert image to base64 for HTML embedding
    img_base64 = base64.b64encode(img_data).decode()
    
    # Render uniform box (no overlay text, just hover effect)
    st.markdown(f"""
    <div class="uniform-img-container" id="img-{img_id}">
        <img src="data:image/png;base64,{img_base64}" alt="Image {img_id}">
    </div>
    """, unsafe_allow_html=True)
    
    # Add expand button with popover for full-size view
    with st.popover("🔍 View Full Size", use_container_width=True):
        pil_img = Image.open(io.BytesIO(img_data))
        st.image(pil_img, use_container_width=True, caption="Full Size Preview")


class ImagePositioningWizard:
    """Step-by-step wizard for image positioning"""
    
    def __init__(self):
        # Initialize wizard state
        if 'wizard_step' not in st.session_state:
            st.session_state.wizard_step = 1
        
        if 'wizard_current_section' not in st.session_state:
            st.session_state.wizard_current_section = 0
        
        if 'content_sections' not in st.session_state:
            st.session_state.content_sections = []
        
        # Inject CSS for uniform images
        inject_uniform_image_css()
    
    def render_wizard(self):
        """Main wizard interface"""
        
        # Progress indicator
        self._render_progress()
        
        # Render current step
        if st.session_state.wizard_step == 1:
            self._step1_header_selection()
        elif st.session_state.wizard_step == 2:
            self._step2_exclude_images()
        elif st.session_state.wizard_step == 3:
            self._step3_assign_images()
        elif st.session_state.wizard_step == 4:
            self._step4_review_and_build()
    
    def _render_progress(self):
        """Show progress bar"""
        steps = ["Select Header", "Exclude Images", "Assign Images", "Review & Build"]
        current = st.session_state.wizard_step
        
        # Wizard header
        st.markdown("""
        <div class="wizard-header">
            <h3>🎯 Image Positioning Wizard</h3>
        </div>
        """, unsafe_allow_html=True)
        
        # Progress bar
        progress_pct = (current / len(steps)) * 100
        st.progress(current / len(steps))
        
        cols = st.columns(4)
        for i, step in enumerate(steps, 1):
            with cols[i-1]:
                if i < current:
                    st.markdown(f"""
                    <div style='text-align: center; padding: 10px; background: #11998e; color: white; border-radius: 8px; margin: 5px;'>
                        <strong>✅ {step}</strong>
                    </div>
                    """, unsafe_allow_html=True)
                elif i == current:
                    st.markdown(f"""
                    <div style='text-align: center; padding: 10px; background: linear-gradient(135deg, #E85D25 0%, #F07C3C 100%); color: white; border-radius: 8px; margin: 5px; box-shadow: 0 4px 12px rgba(232, 93, 37, 0.3);'>
                        <strong>▶️ {step}</strong>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div style='text-align: center; padding: 10px; background: #e2e8f0; color: #718096; border-radius: 8px; margin: 5px;'>
                        <strong>⭕ {step}</strong>
                    </div>
                    """, unsafe_allow_html=True)
        
        st.divider()
    
    def _step1_header_selection(self):
        """Step 1: Select header image"""
        
        st.markdown("## 📌 Step 1: Select Header Image")
        st.markdown("Choose which image appears at the top of your datasheet")
        
        header_image_index = st.session_state.get('header_image_index', 0)
        
        # Show images in grid (4 per row)
        st.markdown("### Available Images:")
        
        num_images = len(st.session_state.extracted_images)
        cols_per_row = 4
        
        for i in range(0, num_images, cols_per_row):
            cols = st.columns(cols_per_row)
            
            for col_idx, img_idx in enumerate(range(i, min(i + cols_per_row, num_images))):
                with cols[col_idx]:
                    img_data = st.session_state.extracted_images[img_idx]
                    
                    # Render uniform image box
                    render_uniform_image(img_data['data'], f"header_{img_idx}")
                    
                    is_current = img_idx == header_image_index
                    
                    if is_current:
                        st.success(f"✅ Current Header")
                        st.button("Selected", key=f"h_{img_idx}", disabled=True, use_container_width=True)
                    else:
                        if st.button(f"Use as Header", key=f"h_{img_idx}", use_container_width=True, type="primary"):
                            st.session_state.header_image_index = img_idx
                            st.success(f"Header set to Image {img_idx + 1}")
                            st.rerun()
        
        # Navigation
        st.divider()
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.info(f"📍 Current: Image {header_image_index + 1}")
        
        with col2:
            if st.button("Next: Exclude Images ➡️", use_container_width=True, type="primary"):
                st.session_state.wizard_step = 2
                st.rerun()
    
    def _step2_exclude_images(self):
        """Step 2: Exclude unwanted images"""
        
        st.markdown("## ⚙️ Step 2: Exclude Unwanted Images")
        st.markdown("Select images you DON'T want to use (header image is protected)")
        
        excluded_images = st.session_state.get('excluded_images', set())
        header_idx = st.session_state.get('header_image_index', 0)
        
        # Quick actions
        col_quick = st.columns(3)
        with col_quick[0]:
            if st.button("✅ Include All", use_container_width=True):
                st.session_state.excluded_images = set()
                st.success("All images included!")
                st.rerun()
        
        with col_quick[1]:
            if st.button("⛔ Exclude All (except header)", use_container_width=True):
                excluded = {img['filename'] for img in st.session_state.extracted_images}
                if header_idx < len(st.session_state.extracted_images):
                    excluded.discard(st.session_state.extracted_images[header_idx]['filename'])
                st.session_state.excluded_images = excluded
                st.warning("All excluded except header")
                st.rerun()
        
        with col_quick[2]:
            included_count = len(st.session_state.extracted_images) - len(excluded_images)
            st.metric("Included Images", included_count)
        
        st.divider()
        
        # Show images in grid (3 per row for better visibility)
        st.markdown("### Click to Exclude/Include:")
        
        num_images = len(st.session_state.extracted_images)
        cols_per_row = 3
        
        for i in range(0, num_images, cols_per_row):
            cols = st.columns(cols_per_row)
            
            for col_idx, img_idx in enumerate(range(i, min(i + cols_per_row, num_images))):
                with cols[col_idx]:
                    img_data = st.session_state.extracted_images[img_idx]
                    filename = img_data['filename']
                    is_excluded = filename in excluded_images
                    is_header = img_idx == header_idx
                    
                    # Render uniform image box
                    render_uniform_image(img_data['data'], f"exclude_{img_idx}")
                    
                    # Status and button
                    if is_header:
                        st.success("🏷️ Header (Protected)")
                    elif is_excluded:
                        st.error("⛔ EXCLUDED")
                        if st.button("✅ Include", key=f"excl_{img_idx}", use_container_width=True, type="primary"):
                            st.session_state.excluded_images.discard(filename)
                            st.rerun()
                    else:
                        st.success("✅ Included")
                        if st.button("⛔ Exclude", key=f"excl_{img_idx}", use_container_width=True):
                            st.session_state.excluded_images.add(filename)
                            st.rerun()
        
        # Navigation
        st.divider()
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("⬅️ Back: Header", use_container_width=True):
                st.session_state.wizard_step = 1
                st.rerun()
        
        with col2:
            if st.button("Next: Assign Images ➡️", use_container_width=True, type="primary"):
                # Parse sections before moving to step 3
                if not st.session_state.content_sections:
                    self._parse_sections()
                st.session_state.wizard_step = 3
                st.session_state.wizard_current_section = 0
                st.rerun()
    
    def _parse_sections(self):
        """Parse markdown into sections"""
        markdown_content = st.session_state.markdown_content
        
        # Remove all existing image tags
        cleaned_content = re.sub(r'\[IMAGE:.*?\]', '', markdown_content, flags=re.DOTALL)
        cleaned_content = re.sub(r'\[IMAGE_PLACEHOLDER:.*?\]', '', cleaned_content, flags=re.DOTALL)
        cleaned_content = re.sub(r'\n\n\n+', '\n\n', cleaned_content)
        
        sections = []
        
        # Split by ## headers
        parts = re.split(r'^## (.+)$', cleaned_content, flags=re.MULTILINE)
        
        # Handle content before first header
        if parts[0].strip():
            sections.append({
                'id': 0,
                'title': 'Title & Introduction',
                'content': parts[0].strip(),
                'image_indices': []
            })
        
        # Process header sections
        for i in range(1, len(parts), 2):
            if i + 1 < len(parts):
                title = parts[i].strip()
                content = parts[i + 1].strip()
                
                sections.append({
                    'id': len(sections),
                    'title': title,
                    'content': content,
                    'image_indices': []
                })
        
        st.session_state.content_sections = sections
    
    def _step3_assign_images(self):
        """Step 3: Assign images to sections (one section at a time)"""
        
        sections = st.session_state.content_sections
        current_idx = st.session_state.wizard_current_section
        
        if current_idx >= len(sections):
            # All sections done
            st.session_state.wizard_step = 4
            st.rerun()
            return
        
        section = sections[current_idx]
        
        # 🧠 AI ANALYSIS: Run OpenAI Vision analysis when first entering Step 3
        if not st.session_state.get('ai_image_analysis_done', False):
            # Get PDF bytes for analysis
            pdf_bytes = None
            if 'uploaded_file_content' in st.session_state:
                try:
                    pdf_bytes = st.session_state.uploaded_file_content.read()
                    st.session_state.uploaded_file_content.seek(0)  # Reset for later use
                except:
                    pass
            
            # Run AI analysis
            section_image_map = analyze_images_with_openai_vision(
                sections=sections,
                extracted_images=st.session_state.extracted_images,
                pdf_bytes=pdf_bytes
            )
        
        # Header
        st.markdown(f"## 📝 Step 3: Assign Images to Sections")
        st.markdown(f"**Section {current_idx + 1} of {len(sections)}**")
        
        # Progress
        progress = (current_idx + 1) / len(sections)
        st.progress(progress)
        
        st.divider()
        
        # 🎯 SPLIT VIEW: Main content area + PDF Preview sidebar
        # Get PDF bytes for preview
        pdf_bytes = None
        if 'uploaded_file_content' in st.session_state:
            try:
                pdf_bytes = st.session_state.uploaded_file_content.read()
                st.session_state.uploaded_file_content.seek(0)
            except:
                pass
        
        # Create two columns: Main (70%) and PDF Preview (30%)
        main_col, pdf_col = st.columns([7, 3])
        
        with main_col:
            # Section info
            st.markdown(f"### 📄 {section['title']}")
            
            # Content preview
            with st.expander("📖 View Section Content", expanded=False):
                content_preview = section['content'][:500]
                if len(section['content']) > 500:
                    content_preview += "..."
                st.text(content_preview)
        
        with pdf_col:
            # 📄 PDF PREVIEW PANEL: One page at a time with navigation
            st.markdown("### 📄 Original PDF Preview")
            
            if pdf_bytes:
                # Get cached PDF pages
                cache_key = 'pdf_preview_pages'
                if cache_key not in st.session_state:
                    # Convert PDF to images (cached)
                    try:
                        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
                        pdf_pages = []
                        
                        with st.spinner("Loading PDF..."):
                            for page_num in range(len(pdf_document)):
                                page = pdf_document[page_num]
                                # Render at 1.5x zoom for good quality
                                pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                                img_data = pix.tobytes("png")
                                pdf_pages.append({
                                    'page_num': page_num + 1,
                                    'image_data': img_data
                                })
                        
                        pdf_document.close()
                        st.session_state[cache_key] = pdf_pages
                        st.success(f"✅ {len(pdf_pages)} pages loaded")
                    except Exception as e:
                        st.error(f"Could not load PDF: {e}")
                        pdf_pages = []
                else:
                    pdf_pages = st.session_state[cache_key]
                
                # Show one page at a time with navigation
                if pdf_pages:
                    total_pages = len(pdf_pages)
                    
                    # Initialize current page index in session state
                    preview_page_key = 'pdf_preview_current_page'
                    if preview_page_key not in st.session_state:
                        st.session_state[preview_page_key] = 0
                    
                    current_page_idx = st.session_state[preview_page_key]
                    
                    # Ensure current page is within bounds
                    if current_page_idx >= total_pages:
                        current_page_idx = 0
                        st.session_state[preview_page_key] = 0
                    if current_page_idx < 0:
                        current_page_idx = total_pages - 1
                        st.session_state[preview_page_key] = total_pages - 1
                    
                    # Navigation buttons
                    nav_col1, nav_col2, nav_col3, nav_col4 = st.columns([1, 1, 1, 1])
                    
                    with nav_col1:
                        if st.button("⏮️ First", key="pdf_first", use_container_width=True):
                            st.session_state[preview_page_key] = 0
                            st.rerun()
                    
                    with nav_col2:
                        if st.button("◀️ Prev", key="pdf_prev", use_container_width=True):
                            if current_page_idx > 0:
                                st.session_state[preview_page_key] = current_page_idx - 1
                            else:
                                st.session_state[preview_page_key] = total_pages - 1  # Wrap to last
                            st.rerun()
                    
                    with nav_col3:
                        if st.button("Next ▶️", key="pdf_next", use_container_width=True):
                            if current_page_idx < total_pages - 1:
                                st.session_state[preview_page_key] = current_page_idx + 1
                            else:
                                st.session_state[preview_page_key] = 0  # Wrap to first
                            st.rerun()
                    
                    with nav_col4:
                        if st.button("Last ⏭️", key="pdf_last", use_container_width=True):
                            st.session_state[preview_page_key] = total_pages - 1
                            st.rerun()
                    
                    # Page number display and jump
                    page_num_col1, page_num_col2 = st.columns([2, 1])
                    
                    with page_num_col1:
                        st.caption(f"Page {current_page_idx + 1} of {total_pages}")
                    
                    with page_num_col2:
                        # Quick jump to page
                        jump_page = st.number_input(
                            "Jump to:",
                            min_value=1,
                            max_value=total_pages,
                            value=current_page_idx + 1,
                            key="pdf_jump",
                            label_visibility="collapsed"
                        )
                        if jump_page != current_page_idx + 1:
                            st.session_state[preview_page_key] = jump_page - 1
                            st.rerun()
                    
                    st.divider()
                    
                    # Display current page in a fixed-height scrollable container
                    current_page = pdf_pages[current_page_idx]
                    
                    # Create a bordered container with fixed max height for scrolling
                    st.markdown("""
                    <style>
                    .pdf-page-viewer {
                        max-height: 500px;
                        overflow-y: auto;
                        overflow-x: hidden;
                        border: 2px solid #e2e8f0;
                        border-radius: 8px;
                        padding: 10px;
                        background: #ffffff;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                    }
                    </style>
                    """, unsafe_allow_html=True)
                    
                    # Display the page image in a scrollable container
                    st.markdown('<div class="pdf-page-viewer">', unsafe_allow_html=True)
                    st.image(
                        current_page['image_data'],
                        use_container_width=True
                    )
                    st.markdown('</div>', unsafe_allow_html=True)
                    
                    # Page info below the image
                    st.caption(f"📄 Page {current_page['page_num']} of {total_pages}")
                    
            else:
                st.info("📄 PDF preview not available")
        
        # Continue with main column for image selection
        with main_col:
            st.divider()
            
            # Current selection
            current_images = section.get('image_indices', [])
            
            if current_images:
                st.markdown(f"**✅ {len(current_images)} image(s) selected:**")
                
                sel_cols = st.columns(min(len(current_images), 4))
                for idx, img_idx in enumerate(current_images):
                    with sel_cols[idx % 4]:
                        if img_idx < len(st.session_state.extracted_images):
                            img_data = st.session_state.extracted_images[img_idx]
                            
                            # Render uniform image box
                            render_uniform_image(img_data['data'], f"selected_{current_idx}_{img_idx}")
                            st.caption(f"#{idx + 1}")
                            
                            if st.button("🗑️ Remove", key=f"rem_{current_idx}_{img_idx}_{idx}", use_container_width=True):
                                current_images.remove(img_idx)
                                section['image_indices'] = current_images
                                st.rerun()
            else:
                st.info("ℹ️ No images selected for this section yet")
            
            st.divider()
            
            # 🧠 AI-FILTERED IMAGES: Show only relevant images for this section
            st.markdown("### 🖼️ Click to Add Images:")
            
            # Toggle for AI filtering
            use_ai_filtering = st.session_state.get('use_ai_image_filtering', True)
            if st.session_state.get('ai_image_analysis_done', False):
                use_ai_filtering = st.checkbox(
                    "🧠 Show only AI-recommended images for this section",
                    value=use_ai_filtering,
                    key=f"ai_filter_toggle_{current_idx}",
                    help="When enabled, only shows images that OpenAI Vision identified as relevant to this section"
                )
                st.session_state['use_ai_image_filtering'] = use_ai_filtering
            
            excluded_images = st.session_state.get('excluded_images', set())
            
            # Get AI mapping if available
            section_image_map = st.session_state.get('ai_image_section_mapping', {})
            section_id = section.get('id')
            
            # Filter available images based on:
            # 1. Not excluded
            # 2. AI relevance to this section (if AI analysis was done)
            all_available = [
                i for i, img in enumerate(st.session_state.extracted_images)
                if img['filename'] not in excluded_images
            ]
            
            if use_ai_filtering and section_image_map and section_id is not None:
                # AI analysis done - filter by relevance
                # Try multiple key formats
                section_key = f"section_{section_id}"  # section_0, section_1, etc.
                section_key_alt = str(section_id)  # "0", "1", etc.
                
                # Find relevant images using any matching key
                relevant_image_indices = []
                for key in [section_key, section_key_alt]:
                    if key in section_image_map:
                        relevant_image_indices = [item['image_index'] for item in section_image_map[key]]
                        break
                
                if relevant_image_indices:
                    # Filter to only show relevant images
                    available_images = [i for i in all_available if i in relevant_image_indices]
                    
                    # Show AI info
                    st.info(f"🧠 AI filtered: Showing {len(available_images)} relevant image(s) out of {len(all_available)} total")
                    
                    # Show relevance reasons
                    matching_key = section_key if section_key in section_image_map else section_key_alt
                    if matching_key in section_image_map:
                        with st.expander("🔍 Why these images?", expanded=False):
                            for img_info in section_image_map[matching_key]:
                                img_idx = img_info['image_index']
                                if img_idx in available_images:
                                    relevance = img_info.get('relevance', 0)
                                    reason = img_info.get('reason', '')
                                    st.caption(f"**Image {img_idx + 1}:** {reason} (Relevance: {relevance:.0%})")
                else:
                    # No relevant images found - show all available
                    available_images = all_available
                    st.warning(f"⚠️ AI found no specific matches for '{section['title']}'. Showing all {len(available_images)} available images.")
            else:
                # No AI analysis - show all available
                available_images = all_available
                if not st.session_state.get('ai_image_analysis_done', False):
                    st.info(f"📊 Showing all {len(available_images)} available images (AI analysis not available)")
                else:
                    st.info(f"📊 Showing all {len(available_images)} available images")
            
            if not available_images:
                st.warning("⚠️ No available images! Go back to Step 2 to include images.")
            else:
                st.caption(f"{len(available_images)} image(s) available for this section")
                
                # Show in grid (4 per row)
                cols_per_row = 4
                
                for i in range(0, len(available_images), cols_per_row):
                    cols = st.columns(cols_per_row)
                    
                    for col_idx, img_idx in enumerate(available_images[i:i+cols_per_row]):
                        with cols[col_idx]:
                            img_data = st.session_state.extracted_images[img_idx]
                            
                            # Render uniform image box
                            render_uniform_image(img_data['data'], f"assign_{current_idx}_{img_idx}")
                            
                            already_selected = img_idx in current_images
                            
                            if already_selected:
                                st.info("✅ Added")
                            else:
                                if st.button(f"➕ Add", key=f"add_{current_idx}_{img_idx}", 
                                           use_container_width=True, type="primary"):
                                    current_images.append(img_idx)
                                    section['image_indices'] = current_images
                                    st.success("Added!")
                                    st.rerun()
        
        # Navigation
        st.divider()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("⬅️ Previous Section" if current_idx > 0 else "⬅️ Back to Exclude", 
                        use_container_width=True):
                if current_idx > 0:
                    st.session_state.wizard_current_section -= 1
                else:
                    st.session_state.wizard_step = 2
                st.rerun()
        
        with col2:
            if st.button("⏭️ Skip This Section", use_container_width=True):
                st.session_state.wizard_current_section += 1
                st.rerun()
        
        with col3:
            if current_idx < len(sections) - 1:
                btn_label = "Next Section ➡️"
            else:
                btn_label = "Review ➡️"
            
            if st.button(btn_label, use_container_width=True, type="primary"):
                st.session_state.wizard_current_section += 1
                st.rerun()
    
    def _step4_review_and_build(self):
        """Step 4: Review all assignments and build PDF"""
        
        st.markdown("## ✅ Step 4: Review & Build PDF")
        st.markdown("Review your image assignments before building")
        
        sections = st.session_state.content_sections
        
        # Summary
        total_images = sum(len(s.get('image_indices', [])) for s in sections)
        sections_with_images = sum(1 for s in sections if s.get('image_indices', []))
        
        col_sum = st.columns(3)
        with col_sum[0]:
            st.metric("Total Sections", len(sections))
        with col_sum[1]:
            st.metric("Sections with Images", sections_with_images)
        with col_sum[2]:
            st.metric("Total Images Assigned", total_images)
        
        st.divider()
        
        # Review each section
        st.markdown("### 📋 Review Assignments:")
        
        for section in sections:
            with st.expander(f"📄 {section['title']}", expanded=False):
                image_indices = section.get('image_indices', [])
                
                if image_indices:
                    st.success(f"✅ {len(image_indices)} image(s) assigned")
                    
                    cols = st.columns(min(len(image_indices), 4))
                    for idx, img_idx in enumerate(image_indices):
                        with cols[idx % 4]:
                            if img_idx < len(st.session_state.extracted_images):
                                img_data = st.session_state.extracted_images[img_idx]
                                
                                # Render uniform image box
                                render_uniform_image(img_data['data'], f"review_{section['id']}_{img_idx}")
                                st.caption(f"Position #{idx + 1}")
                else:
                    st.info("ℹ️ No images assigned to this section")
        
        # Actions
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("⬅️ Back to Assign", use_container_width=True):
                st.session_state.wizard_step = 3
                st.session_state.wizard_current_section = 0
                st.rerun()
        
        with col2:
            if st.button("📄 Build PDF Now", use_container_width=True, type="primary"):
                # Rebuild markdown and trigger PDF build
                self._rebuild_markdown()
                st.session_state.trigger_pdf_build = True
                st.success("✅ Building PDF...")
                st.rerun()
    
    def _rebuild_markdown(self):
        """Rebuild markdown with image tags"""
        new_content_parts = []
        
        for section in st.session_state.content_sections:
            # Add content
            content = section['content']
            
            # Remove any existing image tags
            content = re.sub(r'\[IMAGE:.*?\]', '', content, flags=re.DOTALL)
            content = re.sub(r'\[IMAGE_PLACEHOLDER:.*?\]', '', content, flags=re.DOTALL)
            content = re.sub(r'\n\n\n+', '\n\n', content).strip()
            
            if section['id'] == 0:
                new_content_parts.append(content)
            else:
                new_content_parts.append(f"## {section['title']}")
                new_content_parts.append("")
                new_content_parts.append(content)
            
            # Add images
            image_indices = section.get('image_indices', [])
            excluded_images = st.session_state.get('excluded_images', set())
            
            for img_idx in image_indices:
                if img_idx < len(st.session_state.extracted_images):
                    img_data = st.session_state.extracted_images[img_idx]
                    filename = img_data['filename']
                    
                    if filename not in excluded_images:
                        caption = st.session_state.get('edited_captions', {}).get(filename, f"Figure {img_idx + 1}")
                        new_content_parts.append("")
                        new_content_parts.append(f"[IMAGE: {filename}, caption: \"{caption}\"]")
            
            new_content_parts.append("")
        
        st.session_state.markdown_content = "\n".join(new_content_parts)


def render_wizard_interface():
    """Main entry point for wizard interface"""
    wizard = ImagePositioningWizard()
    wizard.render_wizard()

