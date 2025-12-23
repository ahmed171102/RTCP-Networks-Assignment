from PIL import Image, ImageDraw
import io

def create_movie_mjpeg(num_frames=200):
    colors = [
        (255, 0, 0),      # Red
        (0, 255, 0),      # Green
        (0, 0, 255),      # Blue
        (255, 255, 0),    # Yellow
        (255, 0, 255),    # Magenta
        (0, 255, 255),    # Cyan
    ]
    
    with open("movie. Mjpeg", 'wb') as f:
        for i in range(num_frames):
            img = Image.new('RGB', (320, 240), colors[i % len(colors)])
            draw = ImageDraw. Draw(img)
            draw.text((120, 110), f"Frame {i+1}", fill=(255, 255, 255))
            
            buffer = io. BytesIO()
            img.save(buffer, format='JPEG', quality=80)
            jpeg_data = buffer.getvalue()
            
            f.write(f"{len(jpeg_data):05d}".encode('ascii'))
            f.write(jpeg_data)
        
        print(f"✅ Created movie. Mjpeg with {num_frames} frames")

if __name__ == "__main__":
    create_movie_mjpeg()