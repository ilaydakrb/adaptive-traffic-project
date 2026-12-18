"""Create the project's Kafka topics if they do not exist yet.

    python src/streaming/topics.py [--bootstrap 127.0.0.1:9092]
"""

import argparse

from kafka import KafkaAdminClient
from kafka.admin import NewTopic
from kafka.errors import TopicAlreadyExistsError

DEFAULT_BOOTSTRAP = "127.0.0.1:9092"  # localhost may resolve to ::1, which compose does not bind.
MEASUREMENTS_TOPIC = "traffic.measurements"
DECISIONS_TOPIC = "traffic.decisions"
# Measurements are keyed by intersection_id, so each intersection stays ordered in one partition.
TOPICS = {MEASUREMENTS_TOPIC: 3, DECISIONS_TOPIC: 3}
RETENTION_MS = str(7 * 24 * 3600 * 1000)


def ensure_topics(bootstrap):
    admin = KafkaAdminClient(bootstrap_servers=bootstrap, client_id="traffic-topics")
    try:
        existing = set(admin.list_topics())
        missing = [
            NewTopic(name, num_partitions=partitions, replication_factor=1,
                     topic_configs={"retention.ms": RETENTION_MS})
            for name, partitions in TOPICS.items() if name not in existing
        ]
        if missing:
            try:
                admin.create_topics(missing)
            except TopicAlreadyExistsError:
                pass
        return [topic.name for topic in missing]
    finally:
        admin.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    args = parser.parse_args()
    created = ensure_topics(args.bootstrap)
    for name in TOPICS:
        print(f"{name}: {'oluşturuldu' if name in created else 'zaten var'}")


if __name__ == "__main__":
    main()
