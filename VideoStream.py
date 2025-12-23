"""
================================================================================
                        VIDEO STREAM CLASS
================================================================================
FILE: VideoStream.py
PURPOSE: Reads video frames from an MJPEG file

WHAT IS MJPEG?
--------------
MJPEG (Motion JPEG) is a simple video format where each frame is a 
separate JPEG image stored one after another.

OUR FILE FORMAT:
----------------
Each frame is stored as:
    [5 bytes: frame size in ASCII] [JPEG image data]
    [5 bytes: frame size in ASCII] [JPEG image data]
    ...

Example:
    "04523" + [4523 bytes of JPEG] + "04601" + [4601 bytes of JPEG] + ...

WHY THIS FORMAT?
----------------
- Simple to read and write
- Each frame is independent (good for streaming)
- Easy to understand for learning purposes

================================================================================
"""

import os
from PIL import Image, ImageDraw
import io


class VideoStream:
    """
    Reads video frames from an MJPEG file.
    
    Usage:
    ------
    stream = VideoStream("movie.Mjpeg")
    while True:
        frame = stream.next_frame()
        if frame is None:
            break  # End of video
        # Use the frame (it's JPEG data)
    stream.close()
    """
    
    def __init__(self, filename):
        """
        Open video file for reading.
        
        Parameters:
        -----------
        filename : str
            Path to the MJPEG video file
        """
        self.filename = filename
        self.file = open(filename, 'rb')  # Open in binary read mode
        self.frame_num = 0
    
    def next_frame(self):
        """
        Read and return the next video frame.
        
        How it works:
        1. Read 5 bytes (ASCII number = frame size)
        2. Read that many bytes (= JPEG image)
        3. Return the JPEG data
        
        Returns:
        --------
        bytes : JPEG image data, or None if end of file
        
        Example:
        --------
        frame = stream.next_frame()
        if frame:
            # frame contains JPEG image bytes
            # You can display it or send it over network
        """
        # Step 1: Read the 5-byte size header
        size_data = self.file.read(5)
        
        if not size_data:
            return None  # End of file
        
        try:
            # Step 2: Convert ASCII to integer
            # Example: "04523" -> 4523
            frame_size = int(size_data.decode('ascii'))
            
            # Step 3: Read the actual frame data
            frame_data = self.file.read(frame_size)
            
            self.frame_num += 1
            return frame_data
            
        except ValueError:
            return None  # Invalid data
    
    def get_frame_number(self):
        """
        Get current frame number (1-based).
        
        Returns:
        --------
        int : Number of frames read so far
        """
        return self.frame_num
    
    def close(self):
        """Close the video file."""
        if self.file:
            self.file.close()


# ==================== VIDEO CREATOR ====================

def create_test_video(filename="movie.Mjpeg", num_frames=200):
    """
    Create a test MJPEG video file with colored frames.
    
    This creates a simple video for testing:
    - 200 frames (10 seconds at 20fps)
    - Frames cycle through colors (red, green, blue, etc.)
    - Each frame shows the frame number
    
    Parameters:
    -----------
    filename : str
        Output filename
    num_frames : int
        Number of frames to create
    
    Returns:
    --------
    bool : True if successful, False otherwise
    """
    
    # Colors to cycle through
    colors = [
        ((255, 0, 0), "RED"),
        ((0, 255, 0), "GREEN"),
        ((0, 0, 255), "BLUE"),
        ((255, 255, 0), "YELLOW"),
        ((255, 0, 255), "MAGENTA"),
        ((0, 255, 255), "CYAN"),
    ]
    
    print(f"\n[*] Creating test video: {filename}")
    print(f"    Frames: {num_frames}")
    print(f"    Duration: {num_frames/20:.1f} seconds @ 20fps\n")
    
    with open(filename, 'wb') as f:
        for i in range(num_frames):
            # Get color for this frame
            color_rgb, color_name = colors[i % len(colors)]
            
            # Create a 320x240 image with solid color
            img = Image.new('RGB', (320, 240), color_rgb)
            draw = ImageDraw.Draw(img)
            
            # Add text showing frame number
            text = f"Frame {i+1}"
            # Draw shadow (black)
            draw.text((122, 102), text, fill=(0, 0, 0))
            # Draw text (white)
            draw.text((120, 100), text, fill=(255, 255, 255))
            # Draw color name
            draw.text((132, 142), color_name, fill=(0, 0, 0))
            draw.text((130, 140), color_name, fill=(255, 255, 255))
            
            # Convert to JPEG
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=80)
            jpeg_data = buffer.getvalue()
            
            # Write to file: [5-byte size][JPEG data]
            # {:05d} formats number as 5 digits with leading zeros
            # Example: 4523 -> "04523"
            f.write(f"{len(jpeg_data):05d}".encode('ascii'))
            f.write(jpeg_data)
            
            # Progress indicator
            if (i + 1) % 50 == 0:
                print(f"    Created frame {i+1}/{num_frames}")
    
    print(f"\n[+] Video created: {filename}")
    print(f"    File size: {os.path.getsize(filename) / 1024:.1f} KB\n")
    return True


# ==================== TEST CODE ====================

if __name__ == "__main__":
    """Test the VideoStream class."""
    
    print("=" * 50)
    print("Testing VideoStream Class")
    print("=" * 50)
    
    test_file = "test_video.Mjpeg"
    
    # Create a small test video
    print("\n1. Creating test video with 10 frames...")
    create_test_video(test_file, num_frames=10)
    
    # Read it back
    print("2. Reading video back...")
    stream = VideoStream(test_file)
    
    frame_count = 0
    while True:
        frame = stream.next_frame()
        if frame is None:
            break
        frame_count += 1
        print(f"    Frame {frame_count}: {len(frame)} bytes")
    
    stream.close()
    
    print(f"\n✅ Read {frame_count} frames successfully!")
    
    # Clean up test file
    os.remove(test_file)
    print(f"   Cleaned up test file")
