"""
RTP/RTSP Video Streaming Server
- Handles RTSP commands (SETUP, PLAY, PAUSE, TEARDOWN)
- Streams video via RTP over UDP
- Includes RtpPacket and VideoStream classes
- Can generate test video if file doesn't exist
"""

import socket
import threading
import time
import os


# ==================== RTP PACKET CLASS ====================

class RtpPacket: 
    """
    RTP Packet with 12-byte header + payload. 
    
    Header Format:
    +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
    |V=2|P|X|  CC   |M|     PT      |       Sequence Number         |
    +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
    |                           Timestamp                           |
    +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
    |                             SSRC                              |
    +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
    """
    
    HEADER_SIZE = 12
    
    def __init__(self):
        self.header = bytearray(self.HEADER_SIZE)
        self.payload = b''
    
    def encode(self, version, padding, extension, cc, marker, 
               payload_type, seq_num, timestamp, ssrc, payload):
        """Encode RTP packet with header fields and payload."""
        # Byte 0: Version(2) | Padding(1) | Extension(1) | CC(4)
        self.header[0] = (version << 6) | (padding << 5) | (extension << 4) | cc
        
        # Byte 1:  Marker(1) | Payload Type(7)
        self.header[1] = (marker << 7) | payload_type
        
        # Bytes 2-3: Sequence Number (16 bits, big-endian)
        self.header[2] = (seq_num >> 8) & 0xFF
        self.header[3] = seq_num & 0xFF
        
        # Bytes 4-7: Timestamp (32 bits, big-endian)
        self.header[4] = (timestamp >> 24) & 0xFF
        self.header[5] = (timestamp >> 16) & 0xFF
        self.header[6] = (timestamp >> 8) & 0xFF
        self.header[7] = timestamp & 0xFF
        
        # Bytes 8-11: SSRC (32 bits, big-endian)
        self.header[8] = (ssrc >> 24) & 0xFF
        self. header[9] = (ssrc >> 16) & 0xFF
        self. header[10] = (ssrc >> 8) & 0xFF
        self. header[11] = ssrc & 0xFF
        
        self.payload = payload
    
    def decode(self, byte_stream):
        """Decode RTP packet from byte stream."""
        self.header = bytearray(byte_stream[: self.HEADER_SIZE])
        self.payload = byte_stream[self. HEADER_SIZE:]
    
    def get_packet(self):
        """Return complete RTP packet (header + payload)."""
        return bytes(self.header) + self.payload
    
    def get_payload(self):
        """Return payload only."""
        return self.payload
    
    def get_sequence_number(self):
        """Extract sequence number from header."""
        return (self.header[2] << 8) | self.header[3]
    
    def get_timestamp(self):
        """Extract timestamp from header."""
        return (self.header[4] << 24) | (self.header[5] << 16) | \
               (self. header[6] << 8) | self.header[7]


# ==================== VIDEO STREAM CLASS ====================

class VideoStream: 
    """
    Reads video frames from MJPEG file. 
    Format: [5-byte ASCII length][JPEG data]... 
    """
    
    def __init__(self, filename):
        self.filename = filename
        self.file = open(filename, 'rb')
        self.frame_num = 0
    
    def next_frame(self):
        """Get next frame from video file."""
        data = self.file. read(5)
        if data:
            try:
                frame_length = int(data. decode('ascii'))
                frame_data = self.file.read(frame_length)
                self.frame_num += 1
                return frame_data
            except ValueError:
                return None
        return None
    
    def get_frame_number(self):
        """Return current frame number."""
        return self.frame_num
    
    def close(self):
        """Close video file."""
        if self.file:
            self.file.close()


# ==================== VIDEO GENERATOR ====================

def create_test_video(filename="movie.Mjpeg", num_frames=200):
    """
    Create a test MJPEG video file with colored frames.
    """
    try:
        from PIL import Image, ImageDraw
    except ImportError: 
        print("[!] Pillow not installed. Run: pip install Pillow")
        return False
    
    import io
    
    colors = [
        ((255, 0, 0), "RED"),
        ((0, 255, 0), "GREEN"),
        ((0, 0, 255), "BLUE"),
        ((255, 255, 0), "YELLOW"),
        ((255, 0, 255), "MAGENTA"),
        ((0, 255, 255), "CYAN"),
    ]
    
    print(f"\n[*] Creating test video: {filename}")
    print(f"    Frames: {num_frames}, Duration: {num_frames/20:.1f}s @ 20fps\n")
    
    with open(filename, 'wb') as f:
        for i in range(num_frames):
            color_rgb, color_name = colors[i % len(colors)]
            
            # Create frame
            img = Image. new('RGB', (320, 240), color_rgb)
            draw = ImageDraw. Draw(img)
            
            # Add text
            draw.text((122, 102), f"Frame {i+1}", fill=(0, 0, 0))
            draw.text((120, 100), f"Frame {i+1}", fill=(255, 255, 255))
            draw.text((132, 142), color_name, fill=(0, 0, 0))
            draw.text((130, 140), color_name, fill=(255, 255, 255))
            
            # Convert to JPEG
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=80)
            jpeg_data = buffer.getvalue()
            
            # Write:  [5-byte length][JPEG data]
            f.write(f"{len(jpeg_data):05d}".encode('ascii'))
            f.write(jpeg_data)
            
            if (i + 1) % 50 == 0:
                print(f"    Created frame {i+1}/{num_frames}")
    
    print(f"\n[+] Video created successfully: {filename}\n")
    return True


# ==================== RTSP SERVER ====================

class RTSPServer: 
    """
    RTSP Server with RTP streaming. 
    
    Handles: 
    - SETUP: Initialize stream
    - PLAY: Start RTP streaming
    - PAUSE: Stop streaming
    - TEARDOWN: End session
    """
    
    FRAME_PERIOD = 50  # ms (20 fps)
    MJPEG_TYPE = 26
    
    def __init__(self, port, video_file="movie.Mjpeg"):
        self.port = port
        self.video_file = video_file
        self.client_addr = None
        self.client_rtp_port = None
        self.video_stream = None
        self.rtp_socket = None
        self.session_id = "123456"
        self. seq_num = 0
        self.ssrc = 12345
        self. is_playing = threading.Event()
        self.state = "INIT"
    
    def start(self):
        """Start RTSP server."""
        # Check if video file exists, create if not
        if not os.path. exists(self.video_file):
            print(f"[! ] Video file '{self.video_file}' not found.")
            print("[*] Creating test video...")
            if not create_test_video(self.video_file):
                return
        
        server_socket = socket. socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket. SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket. bind(('', self.port))
        server_socket. listen(5)
        
        print("=" * 50)
        print("     RTP/RTSP VIDEO STREAMING SERVER")
        print("=" * 50)
        print(f"  Port: {self. port}")
        print(f"  Video:  {self.video_file}")
        print("=" * 50)
        print("\nWaiting for client connection.. .\n")
        
        while True:
            client_socket, client_addr = server_socket.accept()
            print(f"[+] Client connected: {client_addr}")
            self.client_addr = client_addr[0]
            
            # Reset state for new client
            self.state = "INIT"
            self.seq_num = 0
            
            thread = threading.Thread(target=self.handle_client, args=(client_socket,))
            thread.daemon = True
            thread.start()
    
    def handle_client(self, client_socket):
        """Handle RTSP requests from client."""
        while True:
            try:
                request = client_socket. recv(1024).decode()
                if not request:
                    break
                
                print(f"\n>>> RTSP Request:\n{request}")
                response = self.process_request(request)
                client_socket. send(response.encode())
                print(f"<<< RTSP Response:\n{response}")
                
            except Exception as e:
                print(f"[! ] Error:  {e}")
                break
        
        print("[! ] Client disconnected")
    
    def process_request(self, request):
        """Process RTSP request and return response."""
        lines = request.split('\r\n')
        request_line = lines[0]. split(' ')
        request_type = request_line[0]
        video_file = request_line[1]
        
        # Extract CSeq
        cseq = 1
        for line in lines: 
            if line. lower().startswith('cseq:'):
                cseq = int(line.split(' ')[1])
                break
        
        if request_type == "SETUP":
            return self.handle_setup(video_file, cseq, lines)
        elif request_type == "PLAY":
            return self.handle_play(cseq)
        elif request_type == "PAUSE":
            return self.handle_pause(cseq)
        elif request_type == "TEARDOWN":
            return self.handle_teardown(cseq)
        else: 
            return f"RTSP/1.0 400 Bad Request\r\nCSeq: {cseq}\r\n\r\n"
    
    def handle_setup(self, video_file, cseq, lines):
        """Handle SETUP request."""
        if self.state != "INIT":
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq: {cseq}\r\n\r\n"
        
        try:
            # Extract client RTP port
            for line in lines: 
                if 'client_port=' in line. lower():
                    self.client_rtp_port = int(line.split('=')[1].strip())
                    break
            
            # Open video stream
            self.video_stream = VideoStream(video_file)
            
            # Create RTP socket
            self.rtp_socket = socket.socket(socket.AF_INET, socket. SOCK_DGRAM)
            
            self.seq_num = 0
            self.state = "READY"
            
            print(f"[+] SETUP: Video={video_file}, RTP Port={self. client_rtp_port}")
            
            return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
            
        except FileNotFoundError: 
            return f"RTSP/1.0 404 Not Found\r\nCSeq: {cseq}\r\n\r\n"
        except Exception as e: 
            print(f"[! ] SETUP error: {e}")
            return f"RTSP/1.0 500 Internal Error\r\nCSeq: {cseq}\r\n\r\n"
    
    def handle_play(self, cseq):
        """Handle PLAY request - start streaming."""
        if self.state != "READY": 
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq:  {cseq}\r\n\r\n"
        
        self.state = "PLAYING"
        self.is_playing. set()
        
        # Start streaming thread
        thread = threading.Thread(target=self.stream_video)
        thread.daemon = True
        thread.start()
        
        print("[+] PLAY:  Started streaming")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
    
    def handle_pause(self, cseq):
        """Handle PAUSE request - stop streaming."""
        if self.state != "PLAYING": 
            return f"RTSP/1.0 455 Method Not Valid\r\nCSeq: {cseq}\r\n\r\n"
        
        self. state = "READY"
        self. is_playing.clear()
        
        print("[+] PAUSE: Stopped streaming")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self. session_id}\r\n\r\n"
    
    def handle_teardown(self, cseq):
        """Handle TEARDOWN request - end session."""
        self.is_playing.clear()
        
        if self.video_stream:
            self.video_stream.close()
            self.video_stream = None
        
        self.state = "INIT"
        
        print("[+] TEARDOWN: Session ended")
        
        return f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {self.session_id}\r\n\r\n"
    
    def stream_video(self):
        """
        Main streaming loop: 
        1. Grab video frame
        2. Add RTP headers
        3. Create UDP segment
        4. Send to UDP socket
        """
        print(f"\n[STREAMING] To {self.client_addr}:{self.client_rtp_port}")
        print("-" * 40)
        
        while self.is_playing.is_set():
            # 1. GRAB VIDEO FRAME
            frame = self.video_stream.next_frame()
            
            if frame is None:
                print("\n[STREAMING] End of video")
                self.is_playing.clear()
                break
            
            # Calculate timestamp
            frame_number = self.video_stream.get_frame_number()
            timestamp = frame_number * self. FRAME_PERIOD
            
            # 2. ADD RTP HEADERS
            rtp_packet = RtpPacket()
            rtp_packet.encode(
                version=2,
                padding=0,
                extension=0,
                cc=0,
                marker=0,
                payload_type=self. MJPEG_TYPE,
                seq_num=self. seq_num,
                timestamp=timestamp,
                ssrc=self.ssrc,
                payload=frame
            )
            
            # 3. CREATE UDP SEGMENT
            packet = rtp_packet. get_packet()
            
            # 4. SEND TO UDP SOCKET
            try:
                self.rtp_socket.sendto(packet, (self.client_addr, self. client_rtp_port))
                print(f"  Sent:  Seq={self.seq_num:04d}, Time={timestamp: 06d}, Size={len(packet)}")
            except Exception as e:
                print(f"[!] Send error: {e}")
                break
            
            self.seq_num += 1
            time.sleep(self.FRAME_PERIOD / 1000.0)


# ==================== MAIN ====================

if __name__ == "__main__":
    import sys
    
    port = 8554
    video_file = "movie.Mjpeg"
    
    if len(sys. argv) > 1:
        port = int(sys.argv[1])
    if len(sys. argv) > 2:
        video_file = sys.argv[2]
    
    server = RTSPServer(port, video_file)
    
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n[!] Server stopped")