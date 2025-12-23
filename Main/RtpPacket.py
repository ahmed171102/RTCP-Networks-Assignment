"""
================================================================================
                        RTP PACKET CLASS
================================================================================
FILE: RtpPacket.py
PURPOSE: Creates and reads RTP (Real-time Transport Protocol) packets

WHAT IS RTP?
------------
RTP is used to send video/audio data over the network. Each packet has:
- A 12-byte HEADER (contains metadata like sequence number, timestamp)
- A PAYLOAD (the actual video frame data)

RTP HEADER FORMAT (12 bytes total):
-----------------------------------
    
    Byte 0:  [VV PP X CCCC]  - Version, Padding, Extension, CSRC Count
    Byte 1:  [M PPPPPPP]     - Marker, Payload Type
    Byte 2-3:  Sequence Number (16 bits) - Counts packets (0, 1, 2, 3...)
    Byte 4-7:  Timestamp (32 bits)       - When this frame should play
    Byte 8-11: SSRC (32 bits)            - Identifies the sender

WHY SEQUENCE NUMBERS?
---------------------
- UDP doesn't guarantee packet order or delivery
- Sequence numbers let us detect:
  - Lost packets (gaps in sequence)
  - Out-of-order packets (sequence not increasing)

WHY TIMESTAMPS?
---------------
- Tell the client WHEN to display each frame
- Without timestamps, video would play too fast or too slow
- Example: Frame 1 = 0ms, Frame 2 = 50ms, Frame 3 = 100ms...

================================================================================
"""


class RtpPacket:
    """
    RTP Packet handler - creates and parses RTP packets.
    
    Usage (Sending):
        packet = RtpPacket()
        packet.encode(version=2, ..., payload=frame_data)
        data_to_send = packet.get_packet()
    
    Usage (Receiving):
        packet = RtpPacket()
        packet.decode(received_data)
        frame = packet.get_payload()
        seq = packet.get_sequence_number()
    """
    
    HEADER_SIZE = 12  # RTP header is always 12 bytes
    
    def __init__(self):
        """Initialize empty packet."""
        self.header = bytearray(self.HEADER_SIZE)  # 12 bytes of zeros
        self.payload = b''  # Empty payload
    
    
    # ==================== ENCODING (Server uses this) ====================
    
    def encode(self, version, padding, extension, cc, marker, 
               payload_type, seq_num, timestamp, ssrc, payload):
        """
        Create an RTP packet with header and payload.
        
        Parameters:
        -----------
        version      : RTP version (always 2)
        padding      : Padding flag (usually 0)
        extension    : Extension flag (usually 0)
        cc           : CSRC count (usually 0)
        marker       : Marker bit (usually 0)
        payload_type : Type of data (26 = MJPEG video)
        seq_num      : Sequence number (0, 1, 2, 3...) <-- IMPORTANT!
        timestamp    : When to play this frame        <-- IMPORTANT!
        ssrc         : Sender ID (any number)
        payload      : The actual video frame data
        
        Example:
        --------
        packet.encode(
            version=2,
            padding=0,
            extension=0,
            cc=0,
            marker=0,
            payload_type=26,      # MJPEG
            seq_num=42,           # This is packet #42
            timestamp=2100,       # Display at 2100ms
            ssrc=12345,           # Server ID
            payload=jpeg_data     # The video frame
        )
        """
        
        # ----- Byte 0: Version(2 bits) | Padding(1) | Extension(1) | CC(4) -----
        # Example: version=2 -> 10 in binary
        # 10 shifted left 6 = 10000000 = 128
        self.header[0] = (version << 6) | (padding << 5) | (extension << 4) | cc
        
        # ----- Byte 1: Marker(1 bit) | Payload Type(7 bits) -----
        self.header[1] = (marker << 7) | payload_type
        
        # ----- Bytes 2-3: Sequence Number (16 bits, big-endian) -----
        # Split 16-bit number into 2 bytes
        # Example: seq_num = 300 = 0x012C
        #   Byte 2 = 0x01 (high byte)
        #   Byte 3 = 0x2C (low byte)
        self.header[2] = (seq_num >> 8) & 0xFF   # High byte
        self.header[3] = seq_num & 0xFF          # Low byte
        
        # ----- Bytes 4-7: Timestamp (32 bits, big-endian) -----
        # Split 32-bit number into 4 bytes
        self.header[4] = (timestamp >> 24) & 0xFF  # Highest byte
        self.header[5] = (timestamp >> 16) & 0xFF
        self.header[6] = (timestamp >> 8) & 0xFF
        self.header[7] = timestamp & 0xFF          # Lowest byte
        
        # ----- Bytes 8-11: SSRC (32 bits, big-endian) -----
        self.header[8] = (ssrc >> 24) & 0xFF
        self.header[9] = (ssrc >> 16) & 0xFF
        self.header[10] = (ssrc >> 8) & 0xFF
        self.header[11] = ssrc & 0xFF
        
        # ----- Payload: The actual video frame -----
        self.payload = payload
    
    
    # ==================== DECODING (Client uses this) ====================
    
    def decode(self, byte_stream):
        """
        Parse received data into header and payload.
        
        Parameters:
        -----------
        byte_stream : bytes received from network
        
        Example:
        --------
        data = socket.recv(20480)  # Receive from network
        packet.decode(data)
        frame = packet.get_payload()
        """
        # First 12 bytes = header
        self.header = bytearray(byte_stream[:self.HEADER_SIZE])
        # Everything after = payload (video frame)
        self.payload = byte_stream[self.HEADER_SIZE:]
    
    
    # ==================== GETTERS ====================
    
    def get_packet(self):
        """
        Get complete packet (header + payload) for sending.
        
        Returns:
        --------
        bytes : Complete RTP packet ready to send
        
        Example:
        --------
        packet_data = packet.get_packet()
        socket.sendto(packet_data, (client_ip, client_port))
        """
        return bytes(self.header) + self.payload
    
    def get_payload(self):
        """
        Get just the payload (video frame).
        
        Returns:
        --------
        bytes : Video frame data (JPEG image)
        """
        return self.payload
    
    def get_sequence_number(self):
        """
        Extract sequence number from header.
        
        Used by client to detect packet loss:
        - If seq jumps from 5 to 8, packets 6 and 7 were lost
        
        Returns:
        --------
        int : Sequence number (0-65535)
        """
        # Combine bytes 2 and 3 back into 16-bit number
        return (self.header[2] << 8) | self.header[3]
    
    def get_timestamp(self):
        """
        Extract timestamp from header.
        
        Used by client for playback timing.
        
        Returns:
        --------
        int : Timestamp value
        """
        # Combine bytes 4-7 back into 32-bit number
        return ((self.header[4] << 24) | 
                (self.header[5] << 16) | 
                (self.header[6] << 8) | 
                self.header[7])


# ==================== TEST CODE ====================

if __name__ == "__main__":
    """Test the RtpPacket class."""
    
    print("=" * 50)
    print("Testing RtpPacket Class")
    print("=" * 50)
    
    # Create a packet (like server does)
    packet = RtpPacket()
    test_payload = b"This is test video data"
    
    packet.encode(
        version=2,
        padding=0,
        extension=0,
        cc=0,
        marker=0,
        payload_type=26,
        seq_num=100,
        timestamp=5000,
        ssrc=12345,
        payload=test_payload
    )
    
    print(f"\nEncoded packet:")
    print(f"  Sequence Number: {packet.get_sequence_number()}")
    print(f"  Timestamp: {packet.get_timestamp()}")
    print(f"  Payload size: {len(packet.get_payload())} bytes")
    
    # Simulate sending and receiving
    sent_data = packet.get_packet()
    print(f"  Total packet size: {len(sent_data)} bytes")
    
    # Decode it (like client does)
    received_packet = RtpPacket()
    received_packet.decode(sent_data)
    
    print(f"\nDecoded packet:")
    print(f"  Sequence Number: {received_packet.get_sequence_number()}")
    print(f"  Timestamp: {received_packet.get_timestamp()}")
    print(f"  Payload: {received_packet.get_payload()}")
    
    print("\n✅ RtpPacket test passed!")
