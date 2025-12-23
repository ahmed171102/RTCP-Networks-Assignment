"""
================================================================================
                    MJPEG VIDEO CONVERTER
================================================================================
Converts standard MJPEG files to our custom format:
    [5-byte ASCII length][JPEG data][5-byte ASCII length][JPEG data]...

Standard MJPEG files use JPEG markers:
    FFD8 = Start of JPEG frame
    FFD9 = End of JPEG frame
================================================================================
"""

import os


def convert_mjpeg_to_custom(input_file, output_file="movie.Mjpeg"):
    """
    Convert a standard MJPEG file to our custom format.
    
    Standard MJPEG: JPEG frames separated by FFD8...FFD9 markers
    Our format: [5-byte length][JPEG data][5-byte length][JPEG data]...
    """
    
    print(f"\n[*] Converting: {input_file}")
    print(f"    Output: {output_file}")
    
    # Read the entire file
    with open(input_file, 'rb') as f:
        data = f.read()
    
    print(f"    Input size: {len(data) / 1024:.1f} KB")
    
    # Find all JPEG frames (start with FFD8, end with FFD9)
    frames = []
    start = 0
    
    while True:
        # Find JPEG start marker (FFD8)
        start = data.find(b'\xff\xd8', start)
        if start == -1:
            break
        
        # Find JPEG end marker (FFD9)
        end = data.find(b'\xff\xd9', start)
        if end == -1:
            break
        
        # Extract frame (including markers)
        frame = data[start:end + 2]
        frames.append(frame)
        
        start = end + 2
    
    print(f"    Found {len(frames)} frames")
    
    if len(frames) == 0:
        print("[!] No JPEG frames found!")
        return False
    
    # Write to our custom format
    with open(output_file, 'wb') as f:
        for i, frame in enumerate(frames):
            # Write 5-byte length header
            length_str = f"{len(frame):05d}"
            f.write(length_str.encode('ascii'))
            # Write frame data
            f.write(frame)
    
    output_size = os.path.getsize(output_file)
    print(f"    Output size: {output_size / 1024:.1f} KB")
    print(f"\n[+] Conversion complete!")
    print(f"    Duration: ~{len(frames) / 20:.1f} seconds @ 20fps")
    
    return True


def create_simple_test_video(output_file="movie.Mjpeg", num_frames=100):
    """
    Create a simple test video without requiring Pillow.
    Uses a minimal valid JPEG image.
    """
    
    # Minimal 8x8 red JPEG (created beforehand, base64 decoded)
    # This is a tiny valid JPEG that displays as a red square
    import base64
    
    # A small valid JPEG (8x8 pixels, solid color)
    jpeg_base64 = (
        "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkS"
        "Ew8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJ"
        "CQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIy"
        "MjIyMjIyMjIyMjIyMjL/wAARCAAIAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEA"
        "AAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIh"
        "MUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6"
        "Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZ"
        "mqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx"
        "8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREA"
        "AgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAV"
        "YnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hp"
        "anN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPE"
        "xcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwD3"
        "+iiigD//2Q=="
    )
    
    jpeg_data = base64.b64decode(jpeg_base64)
    
    print(f"\n[*] Creating simple test video: {output_file}")
    print(f"    Frames: {num_frames}")
    
    with open(output_file, 'wb') as f:
        for i in range(num_frames):
            f.write(f"{len(jpeg_data):05d}".encode('ascii'))
            f.write(jpeg_data)
    
    print(f"[+] Created {output_file}")
    return True


if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("         MJPEG VIDEO CONVERTER")
    print("=" * 60)
    
    # Check for sample files
    sample_files = [
        "sample_video.mjpeg",
        "sample-mjpeg-files-sample_640x360.mjpeg",
        "sample-mjpeg-files-sample_1280x720_surfing_with_audio.mjpeg"
    ]
    
    converted = False
    for sample in sample_files:
        if os.path.exists(sample):
            print(f"\nFound: {sample}")
            if convert_mjpeg_to_custom(sample, "movie.Mjpeg"):
                converted = True
                break
    
    if not converted:
        print("\nNo sample MJPEG files found.")
        print("Creating a simple test video instead...")
        try:
            from VideoStream import create_test_video
            create_test_video("movie.Mjpeg", 200)
        except:
            create_simple_test_video("movie.Mjpeg", 100)
    
    print("\n" + "=" * 60)
    print("  Video file ready: movie.Mjpeg")
    print("=" * 60)
    print("\n  HOW TO RUN:")
    print("  -----------")
    print("  Terminal 1 (Server):")
    print("      python Server_Clean.py")
    print("")
    print("  Terminal 2 (Client):")
    print("      python Client_Clean.py 127.0.0.1 8554 25000 movie.Mjpeg")
    print("=" * 60)
