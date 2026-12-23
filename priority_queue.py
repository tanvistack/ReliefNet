
import heapq


class EmergencyPriorityQueue:
    """
    Process emergency requests by priority score.

    Higher scores are processed first.
    A Min Heap is used by storing negative scores.
    """

    def __init__(self):
        self._heap = []
        self._counter = 0

    def add_request(self, request_id, priority_score):
        """Add an emergency request to the queue."""

        self._counter += 1

        heapq.heappush(
            self._heap,
            (
                -int(priority_score),
                self._counter,
                request_id
            )
        )

    def get_next_request(self):
        """Remove and return the highest-priority request."""

        if not self._heap:
            return None

        negative_score, counter, request_id = heapq.heappop(
            self._heap
        )

        return {
            "request_id": request_id,
            "priority_score": -negative_score
        }

    def peek(self):
        """View the highest-priority request without removing it."""

        if not self._heap:
            return None

        negative_score, counter, request_id = self._heap[0]

        return {
            "request_id": request_id,
            "priority_score": -negative_score
        }

    def is_empty(self):
        """Check whether the queue is empty."""

        return len(self._heap) == 0

    def size(self):
        """Return the number of queued requests."""

        return len(self._heap)


if __name__ == "__main__":
    queue = EmergencyPriorityQueue()

    queue.add_request("REQ101", 95)
    queue.add_request("REQ102", 60)
    queue.add_request("REQ103", 80)

    print("Next request:", queue.peek())

    print("\nProcessing requests:")

    while not queue.is_empty():
        print(queue.get_next_request())
