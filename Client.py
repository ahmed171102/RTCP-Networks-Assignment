"""
RTP/RTSP Video Streaming Client
- Sends RTSP commands (SETUP, PLAY, PAUSE, TEARDOWN)
- Receives video via RTP over UDP
- Includes RtpPacket class and GUI
"""

import socket
import threading
import tkinter as tk
from tkinter import messagebox
import io


# ==================== RTP PACKET CLASS ====================

class RtpPacket:
    """
    RTP Packet with 12-byte header + payload.
    """
    
    HEADER_SIZE = 12
    
    def __init__(self):
        self.header = bytearray(self.HEADER_SIZE)
        self.payload = b''
    
    def encode(self, version, padding, extension, cc, marker, 
               payload_type, seq_num, timestamp, ssrc, payload):
        """Encode RTP packet with header fields and payload."""
        self.header[0] = (version << 6) | (padding << 5) | (extension << 4) | cc
        self.header[1] = (marker << 7) | payload_type
        self.header[2] = (seq_num >> 8) & 0xFF
        self.header[3] = seq_num & 0xFF
        self.header[4] = (timestamp >> 24) & 0xFF
        self. header[5] = (timestamp >> 16) & 0xFF
        self.header[6] = (timestamp >> 8) & 0xFF
        self.header[7] = timestamp & 0xFF
        self.header[8] = (ssrc >> 24) & 0xFF
        self.header[9] = (ssrc >> 16) & 0xFF
        self.header[10] = (ssrc >> 8) & 0xFF
        self.header[11] = ssrc & 0xFF
        self.payload = payload
    
    def decode(self, byte_stream):
        """Decode RTP packet from byte stream."""
        self.header = bytearray(byte_stream[:self. HEADER_SIZE])
        self.payload = byte_stream[self.HEADER_SIZE:]
    
    def get_packet(self):
        """Return complete RTP packet."""
        return bytes(self.header) + self.payload
    
    def get_payload(self):
        """Return payload only."""
        return self.payload
    
    def get_sequence_number(self):
        """Extract sequence number."""
        return (self.header[2] << 8) | self.header[3]
    
    def get_timestamp(self):
        """Extract timestamp."""
        return (self.header[4] << 24) | (self.header[5] << 16) | \
               (self.header[6] << 8) | self.header[7]


# ==================== RTSP CLIENT ====================

class RTSPClient:
    """
    RTSP Client with RTP reception and GUI.
    
    Commands:
    - SETUP: Initialize stream
    - PLAY:  Start receiving
    - PAUSE:  Stop receiving
    - TEARDOWN: End session
    """
    
    INIT = 0
    READY = 1
    PLAYING = 2
    
    def __init__(self, master, server_addr, server_port, rtp_port, video_file):
        self.master = master
        self. server_addr = server_addr
        self.server_port = int(server_port)
        self.rtp_port = int(rtp_port)
        self.video_file = video_file
        
        # State
        self.state = self.INIT
        self.rtsp_seq = 0
        self.session_id = None
        
        # Sockets
        self. rtsp_socket = None
        self.rtp_socket = None
        
        # Threading
        self.play_event = threading.Event()
        self.teardown_ack = False
        
        # Stats
        self.frame_count = 0
        self.packets_lost = 0
        self.last_seq = -1
        
        # Check for Pillow
        try:
            from PIL import Image, ImageTk
            self.has_pillow = True
        except ImportError:
            self. has_pillow = False
            print("[!] Pillow not installed.  Video display disabled.")
            print("    Run: pip install Pillow")
        
        self.setup_gui()
        self.connect_to_server()
    
    def setup_gui(self):
        """Create GUI with video display and buttons."""
        self. master.title("RTP/RTSP Video Client")
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.master.configure(bg='#2b2b2b')
        
        # Main frame
        main_frame = tk. Frame(self.master, bg='#2b2b2b')
        main_frame.pack(padx=15, pady=15)
        
        # Video display
        self.video_label = tk.Label(
            main_frame,
            text="Click 'Setup' then 'Play'",
            bg="black",
            fg="white",
            width=45,
            height=15,
            font=('Arial', 12)
        )
        self.video_label.pack(pady=10)
        
        # Buttons
        btn_frame = tk. Frame(main_frame, bg='#2b2b2b')
        btn_frame.pack(pady=10)
        
        btn_config = {'width': 10, 'font': ('Arial', 10), 'pady': 5}
        
        tk.Button(btn_frame, text="Setup", command=self. setup_movie,
                  bg='#4CAF50', fg='white', **btn_config).grid(row=0, column=0, padx=5)
        
        tk.Button(btn_frame, text="Play", command=self.play_movie,
                  bg='#2196F3', fg='white', **btn_config).grid(row=0, column=1, padx=5)
        
        tk.Button(btn_frame, text="Pause", command=self.pause_movie,
                  bg='#FF9800', fg='white', **btn_config).grid(row=0, column=2, padx=5)
        
        tk.Button(btn_frame, text="Teardown", command=self.teardown_movie,
                  bg='#f44336', fg='white', **btn_config).grid(row=0, column=3, padx=5)
        
        # Status
        self.status_label = tk.Label(main_frame, text="State:  INIT",
                                      bg='#2b2b2b', fg='white', font=('Arial', 10))
        self.status_label.pack(pady=5)
        
        self.stats_label = tk.Label(main_frame, text="Frames: 0 | Lost: 0",
                                     bg='#2b2b2b', fg='#888', font=('Arial', 9))
        self.stats_label.pack()
    
    def connect_to_server(self):
        """Connect to RTSP server via TCP."""
        try:
            self.rtsp_socket = socket.socket(socket. AF_INET, socket.SOCK_STREAM)
            self.rtsp_socket.connect((self.server_addr, self.server_port))
            print(f"[+] Connected to {self.server_addr}:{self.server_port}")
        except Exception as e: 
            messagebox.showerror("Error", f"Cannot connect to server:\n{e}")
            self.master.destroy()
    
    def setup_movie(self):
        """Send SETUP request."""
        if self.state != self.INIT:
            messagebox.showwarning("Warning", "Already set up!")
            return
        
        self.rtsp_seq += 1
        request = (
            f"SETUP {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Transport: RTP/UDP; client_port={self. rtp_port}\r\n\r\n"
        )
        
        self.rtsp_socket.send(request.encode())
        print(f"\n>>> SETUP:\n{request}")
        
        if self. parse_response() == 200:
            self.state = self.READY
            self.status_label.config(text="State: READY")
            
            # Open RTP socket
            self.rtp_socket = socket.socket(socket.AF_INET, socket. SOCK_DGRAM)
            self.rtp_socket.settimeout(0.5)
            self.rtp_socket. bind(('', self.rtp_port))
            print(f"[+] RTP socket on port {self.rtp_port}")
    
    def play_movie(self):
        """Send PLAY request."""
        if self.state != self.READY: 
            messagebox. showwarning("Warning", "Click Setup first!")
            return
        
        self.rtsp_seq += 1
        request = (
            f"PLAY {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n\r\n"
        )
        
        self. rtsp_socket. send(request.encode())
        print(f"\n>>> PLAY:\n{request}")
        
        if self.parse_response() == 200:
            self. state = self. PLAYING
            self. status_label.config(text="State:  PLAYING")
            
            # Start RTP reception
            self.play_event.set()
            thread = threading.Thread(target=self.receive_rtp)
            thread.daemon = True
            thread.start()
    
    def pause_movie(self):
        """Send PAUSE request."""
        if self.state != self.PLAYING: 
            messagebox.showwarning("Warning", "Not playing!")
            return
        
        self.rtsp_seq += 1
        request = (
            f"PAUSE {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n\r\n"
        )
        
        self. rtsp_socket. send(request.encode())
        print(f"\n>>> PAUSE:\n{request}")
        
        if self.parse_response() == 200:
            self. state = self. READY
            self.status_label.config(text="State:  PAUSED")
            self.play_event. clear()
    
    def teardown_movie(self):
        """Send TEARDOWN request."""
        if self.state == self.INIT:
            messagebox.showwarning("Warning", "Not set up!")
            return
        
        self.rtsp_seq += 1
        request = (
            f"TEARDOWN {self.video_file} RTSP/1.0\r\n"
            f"CSeq: {self.rtsp_seq}\r\n"
            f"Session: {self.session_id}\r\n\r\n"
        )
        
        self. rtsp_socket. send(request.encode())
        print(f"\n>>> TEARDOWN:\n{request}")
        
        if self.parse_response() == 200:
            self.state = self. INIT
            self.status_label. config(text="State: INIT")
            self.teardown_ack = True
            self.play_event.clear()
            
            if self.rtp_socket: 
                self.rtp_socket.close()
    
    def parse_response(self):
        """Parse RTSP response."""
        try:
            response = self.rtsp_socket.recv(1024).decode()
            print(f"<<< Response:\n{response}")
            
            lines = response.split('\r\n')
            status = int(lines[0]. split(' ')[1])
            
            for line in lines: 
                if line. lower().startswith('session:'):
                    self.session_id = line.split(' ')[1]. split(';')[0]
            
            return status
        except Exception as e:
            print(f"[!] Parse error: {e}")
            return -1
    
    def receive_rtp(self):
        """Receive RTP packets and display video."""
        print("\n[RTP] Receiving...")
        
        while self. play_event.is_set() and not self.teardown_ack:
            try:
                data, _ = self.rtp_socket.recvfrom(65535)
                
                if data: 
                    rtp = RtpPacket()
                    rtp.decode(data)
                    
                    seq = rtp.get_sequence_number()
                    
                    # Check for packet loss
                    if self.last_seq != -1 and seq > self.last_seq + 1:
                        self.packets_lost += (seq - self.last_seq - 1)
                    self.last_seq = seq
                    
                    # Display frame
                    self.display_frame(rtp. get_payload())
                    self.frame_count += 1
                    self.update_stats()
                    
            except socket.timeout:
                continue
            except Exception as e: 
                if self.play_event.is_set():
                    print(f"[!] RTP error: {e}")
                break
    
    def display_frame(self, frame_data):
        """Display video frame."""
        if not self.has_pillow:
            return
        
        try:
            from PIL import Image, ImageTk
            image = Image.open(io.BytesIO(frame_data))
            photo = ImageTk. PhotoImage(image)
            self.video_label.configure(image=photo)
            self.video_label.image = photo
        except Exception as e:
            print(f"[!] Display error:  {e}")
    
    def update_stats(self):
        """Update statistics display."""
        self. stats_label.config(text=f"Frames: {self.frame_count} | Lost: {self.packets_lost}")
    
    def on_closing(self):
        """Handle window close."""
        if self.state != self.INIT: 
            self.teardown_movie()
        if self.rtsp_socket: 
            self.rtsp_socket.close()
        self.master.destroy()


# ==================== MAIN ====================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) != 5:
        print("\n" + "=" * 50)
        print("     RTP/RTSP VIDEO STREAMING CLIENT")
        print("=" * 50)
        print("\nUsage:")
        print("  python Client.py <Server_IP> <Server_Port> <RTP_Port> <Video_File>")
        print("\nExample:")
        print("  python Client. py 127.0.0.1 8554 25000 movie. Mjpeg")
        print("=" * 50 + "\n")
        sys.exit(1)
    
    server_addr = sys.argv[1]
    server_port = sys.argv[2]
    rtp_port = sys.argv[3]
    video_file = sys.argv[4]
    
    print("\n" + "=" * 50)
    print("     RTP/RTSP VIDEO STREAMING CLIENT")
    print("=" * 50)
    print(f"  Server: {server_addr}:{server_port}")
    print(f"  RTP Port: {rtp_port}")
    print(f"  Video:  {video_file}")
    print("=" * 50 + "\n")
    
    root = tk.Tk()
    client = RTSPClient(root, server_addr, server_port, rtp_port, video_file)
    root.mainloop()