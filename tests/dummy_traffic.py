import socket
import struct
import time
import argparse
import csv


HOST = "127.0.0.1"

TYPE_DATA = 1
TYPE_ACK = 2

HDR_LEN = 12
MAX_PAYLOAD = 65495
MAX_PKT = HDR_LEN + MAX_PAYLOAD

HEADER_FORMAT = "!BBHII"


def crc32(data):
    crc = 0xFFFFFFFF

    for byte in data:
        crc ^= byte

        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xEDB88320
            else:
                crc >>= 1

    return crc ^ 0xFFFFFFFF


def create_packet(packet_type, num, payload=b"", flags=0):
    header = struct.pack(
        HEADER_FORMAT,
        packet_type,
        flags,
        len(payload),
        num,
        0
    )

    crc = crc32(header + payload)

    header = struct.pack(
        HEADER_FORMAT,
        packet_type,
        flags,
        len(payload),
        num,
        crc
    )

    return header + payload

def parse_packet(packet):
    if len(packet) < HDR_LEN:
        raise ValueError("Packet too short")

    packet_type, flags, length, num, received_crc = struct.unpack(
        HEADER_FORMAT, packet[:HDR_LEN]
    )

    payload = packet[HDR_LEN:]

    header = struct.pack(
        HEADER_FORMAT,
        packet_type,
        flags,
        length,
        num,
        0
    )

    if crc32(header + payload) != received_crc:
        raise ValueError("CRC mismatch")

    if packet_type not in (TYPE_DATA, TYPE_ACK):
        raise ValueError("Invalid packet type")

    if length != len(payload):
        raise ValueError("Invalid payload length")

    return packet_type, flags, length, num, payload

def test_relay():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))

        sender.settimeout(2.0)
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        packet = create_packet(TYPE_DATA, 0, b"A" * 1024)
        ack = create_packet(TYPE_ACK, 0)

        start = time.monotonic_ns()

        sender.sendto(packet, emulator_addr)

        received_data, source = receiver.recvfrom(MAX_PKT)

        assert received_data == packet
        assert source == emulator_addr

        print("DATA relay passed")

        receiver.sendto(ack, source)

        received_ack, source = sender.recvfrom(MAX_PKT)

        end = time.monotonic_ns()

        assert received_ack == ack
        assert source == emulator_addr

        print("ACK relay passed")

        rtt_ms = (end - start) / 1_000_000

        print(f"RTT: {rtt_ms:.3f} ms")

    finally:
        sender.close()
        receiver.close()

def test_fifo():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        packets = [
            create_packet(TYPE_DATA, i, b"A" * 1024)
            for i in range(10)
        ]

        for packet in packets:
            sender.sendto(packet, emulator_addr)

        received_order = []

        for _ in range(10):
            packet, source = receiver.recvfrom(MAX_PKT)

            assert source == emulator_addr

            packet_type, flags, length, num, payload = parse_packet(packet)

            received_order.append(num)

        assert received_order == list(range(10))

        print("FIFO test passed")
        print("Received order:", received_order)

    finally:
        sender.close()
        receiver.close()
def test_queue():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        packets = [
            create_packet(TYPE_DATA, i, b"A" * 1024)
            for i in range(10)
        ]

        for packet in packets:
            sender.sendto(packet, emulator_addr)

        received_order = []

        while True:
            try:
                packet, source = receiver.recvfrom(MAX_PKT)

                assert source == emulator_addr

                packet_type, flags, length, num, payload = parse_packet(packet)

                received_order.append(num)

            except socket.timeout:
                break

        print("Received packets:", received_order)
        print("Received count:", len(received_order))
        print("Missing count:", 10 - len(received_order))

        assert received_order == [0, 1, 2, 3]

        print("Queue overflow test passed")

    finally:
        sender.close()
        receiver.close()

def test_ack_fifo():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))

        sender.settimeout(2.0)
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        # Register sender address
        packet = create_packet(TYPE_DATA, 0, b"A" * 1024)
        sender.sendto(packet, emulator_addr)
        receiver.recvfrom(MAX_PKT)

        # Create ACK packets
        packets = [
            create_packet(TYPE_ACK, i)
            for i in range(10)
        ]

        for packet in packets:
            receiver.sendto(packet, emulator_addr)

        received_order = []

        for _ in range(10):
            packet, source = sender.recvfrom(MAX_PKT)

            assert source == emulator_addr

            packet_type, flags, length, num, payload = parse_packet(packet)

            assert packet_type == TYPE_ACK

            received_order.append(num)

        assert received_order == list(range(10))

        print("ACK FIFO test passed")
        print("Received order:", received_order)

    finally:
        sender.close()
        receiver.close()

def test_ack_queue():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))

        sender.settimeout(2.0)
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        # Register sender address
        packet = create_packet(TYPE_DATA, 0, b"A" * 1024)
        sender.sendto(packet, emulator_addr)
        receiver.recvfrom(MAX_PKT)

        packets = [
            create_packet(TYPE_ACK, i)
            for i in range(10)
        ]

        for packet in packets:
            receiver.sendto(packet, emulator_addr)

        received_order = []

        while True:
            try:
                packet, source = sender.recvfrom(MAX_PKT)

                assert source == emulator_addr

                packet_type, flags, length, num, payload = parse_packet(packet)

                assert packet_type == TYPE_ACK

                received_order.append(num)

            except socket.timeout:
                break

        print("Received ACKs:", received_order)
        print("Received count:", len(received_order))
        print("Missing count:", 10 - len(received_order))

        assert received_order == [0, 1, 2, 3]

        print("ACK queue overflow test passed")

    finally:
        sender.close()
        receiver.close()

def test_loss():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        for i in range(10):
            packet = create_packet(TYPE_DATA, i, b"A" * 1024)
            sender.sendto(packet, emulator_addr)

        try:
            receiver.recvfrom(MAX_PKT)
            raise AssertionError("Packet should have been dropped")

        except socket.timeout:
            print("100% packet loss test passed")

    finally:
        sender.close()
        receiver.close()


def test_corruption():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        for i in range(10):
            original = create_packet(TYPE_DATA, i, b"A" * 1024)

            sender.sendto(original, emulator_addr)

            received, source = receiver.recvfrom(MAX_PKT)

            assert source == emulator_addr
            assert len(original) == len(received)

            different_bits = sum(
                (a ^ b).bit_count()
                for a, b in zip(original, received)
            )

            assert different_bits == 1

            print(f"Packet {i}: {different_bits} bit changed")

        print("Corruption test passed")

    finally:
        sender.close()
        receiver.close()


def test_duplication():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        for i in range(10):
            packet = create_packet(TYPE_DATA, i, b"A" * 1024)
            sender.sendto(packet, emulator_addr)

        received_order = []

        for _ in range(20):
            packet, source = receiver.recvfrom(MAX_PKT)

            assert source == emulator_addr

            packet_type, flags, length, num, payload = parse_packet(packet)

            received_order.append(num)

        expected = [
            i for i in range(10) for _ in range(2)
        ]

        assert received_order == expected

        print("Duplication test passed")
        print("Received order:", received_order)

    finally:
        sender.close()
        receiver.close()


def test_reordering():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        for i in range(10):
            packet = create_packet(TYPE_DATA, i, b"A" * 1024)
            sender.sendto(packet, emulator_addr)

        received_order = []

        for _ in range(10):
            packet, source = receiver.recvfrom(MAX_PKT)

            assert source == emulator_addr

            packet_type, flags, length, num, payload = parse_packet(packet)

            received_order.append(num)

        expected = [1, 0, 3, 2, 5, 4, 7, 6, 9, 8]

        assert received_order == expected

        print("Reordering test passed")
        print("Received order:", received_order)

    finally:
        sender.close()
        receiver.close()

def test_determinism():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        for i in range(50):
            packet = create_packet(TYPE_DATA, i, b"A" * 1024)
            sender.sendto(packet, emulator_addr)

        received_packets = []

        while True:
            try:
                packet, source = receiver.recvfrom(MAX_PKT)
                assert source == emulator_addr
                received_packets.append(packet.hex())

            except socket.timeout:
                break

        for packet in received_packets:
            print(packet)

    finally:
        sender.close()
        receiver.close()


def test_probability():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sender.bind((HOST, 0))
        receiver.bind((HOST, 9002))
        receiver.settimeout(2.0)

        emulator_addr = (HOST, 9001)

        total = 1000
        received = 0

        for i in range(total):
            packet = create_packet(TYPE_DATA, i, b"A" * 1024)
            sender.sendto(packet, emulator_addr)
            time.sleep(0.001)

            receiver.setblocking(False)

            while True:
                try:
                    receiver.recvfrom(MAX_PKT)
                    received += 1
                except BlockingIOError:
                    break

        receiver.settimeout(2.0)

        while True:
            try:
                receiver.recvfrom(MAX_PKT)
                received += 1
            except socket.timeout:
                break

        lost = total - received
        loss_rate = lost / total

        print("Sent:", total)
        print("Received:", received)
        print("Lost:", lost)
        print("Loss rate:", loss_rate)

        assert 0.15 <= loss_rate <= 0.25

        print("Probability test passed")

    finally:
        sender.close()
        receiver.close()

def test_actions():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    receiver.bind((HOST, 9002))
    receiver.settimeout(1.0)

    packets = [
        create_packet(TYPE_DATA, i, b"A" * 1024)
        for i in range(12)
    ]

    for packet in packets:
        sender.sendto(packet, (HOST, 9001))

    received = []

    while True:
        try:
            raw, addr = receiver.recvfrom(MAX_PKT)

            assert addr == (HOST, 9001)

            received.append(raw)

        except socket.timeout:
            break

    expected = [0, 1, 3, 4, 5, 6, 6, 8, 7, 10, 11, 9]

    assert len(received) == len(expected)

    for raw, num in zip(received, expected):

        original = packets[num]

        if num == 4:
            assert len(raw) == len(original)

            different_bits = sum(
                (a ^ b).bit_count()
                for a, b in zip(raw, original)
            )

            assert different_bits == 1

        else:
            assert raw == original

    print("Received order:", expected)
    print("All scripted action tests passed")

    sender.close()
    receiver.close()

def test_ack_actions():
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    sender.settimeout(1.0)
    receiver.settimeout(1.0)
    receiver.bind((HOST, 9002))

    # Register sender address
    packet = create_packet(TYPE_DATA, 0, b"A" * 1024)
    sender.sendto(packet, (HOST, 9001))

    raw, addr = receiver.recvfrom(MAX_PKT)
    assert raw == packet

    # Send 6 ACK packets
    packets = [
        create_packet(TYPE_ACK, i, b"")
        for i in range(6)
    ]

    for packet in packets:
        receiver.sendto(packet, (HOST, 9001))

    received = []

    while True:
        try:
            raw, addr = sender.recvfrom(MAX_PKT)
            assert addr == (HOST, 9001)
            received.append(raw)

        except socket.timeout:
            break

    expected = [0, 1, 3, 4, 4, 5]

    assert received == [packets[i] for i in expected]

    print("Received ACK order:", expected)
    print("ACK action test passed")

    sender.close()
    receiver.close()

if __name__ == "__main__":
    test_fifo()