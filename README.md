## Emulator Tests

The dummy traffic generator in `tests/dummy_traffic.py`
tests the emulator independently of the real sender and receiver.

| Test function | Scenario |
|---------------|----------|
| test_relay() | baseline.conf |
| test_fifo() | baseline.conf |
| test_ack_fifo() | baseline.conf |
| test_queue() | queue_test.conf |
| test_ack_queue() | ack_queue_test.conf |

Select the desired test function in the main block of
`tests/dummy_traffic.py`.

Start the emulator:

```bash
make
mkdir -p runs/scratch
./bin/emulator scenarios/baseline.conf
```

Run the test in a separate terminal:

```bash
python3 tests/dummy_traffic.py
```

Restart the emulator before each test.
Stop it with Ctrl+C to flush the logs.

Relay, FIFO and queue overflow tests passed in both
directions. Actual timing tolerance requires further
verification due to scheduling delays observed in Docker.