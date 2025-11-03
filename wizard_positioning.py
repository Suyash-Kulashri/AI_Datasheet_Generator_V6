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
        
        # Header
        st.markdown(f"## 📝 Step 3: Assign Images to Sections")
        st.markdown(f"**Section {current_idx + 1} of {len(sections)}**")
        
        # Progress
        progress = (current_idx + 1) / len(sections)
        st.progress(progress)
        
        st.divider()
        
        # Section info
        st.markdown(f"### 📄 {section['title']}")
        
        # Content preview
        with st.expander("📖 View Section Content", expanded=False):
            content_preview = section['content'][:500]
            if len(section['content']) > 500:
                content_preview += "..."
            st.text(content_preview)
        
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
        
        # Available images (filtered by exclusions)
        st.markdown("### 🖼️ Click to Add Images:")
        
        excluded_images = st.session_state.get('excluded_images', set())
        available_images = [
            i for i, img in enumerate(st.session_state.extracted_images)
            if img['filename'] not in excluded_images
        ]
        
        if not available_images:
            st.warning("⚠️ No available images! Go back to Step 2 to include images.")
        else:
            st.caption(f"{len(available_images)} images available")
            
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

