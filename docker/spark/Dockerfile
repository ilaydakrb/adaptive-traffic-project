# apache/spark:4.3.0-python3 plus the Structured Streaming Kafka connector.
# The base image has no Kafka source/sink jars, and its spark user has HOME=/nonexistent, so
# `--packages` (Ivy download at submit time) would also need spark.jars.ivy. Baking the jars in
# keeps the job offline and reproducible. Versions follow spark-sql-kafka-0-10_2.13 4.3.0's POM.
FROM apache/spark:4.3.0-python3

ARG MAVEN=https://repo1.maven.org/maven2
ADD --chown=spark:spark --chmod=644 --checksum=sha256:3e458fbf575e8bcdb58f2f3b1a6c51b60e47a75c627f242bc6911fb04de6939b \
    ${MAVEN}/org/apache/spark/spark-sql-kafka-0-10_2.13/4.3.0/spark-sql-kafka-0-10_2.13-4.3.0.jar /opt/spark/jars/
ADD --chown=spark:spark --chmod=644 --checksum=sha256:e36eeca0a3950518567fa8d744e9948880fdc79a478baadad00e305d145d97c9 \
    ${MAVEN}/org/apache/spark/spark-token-provider-kafka-0-10_2.13/4.3.0/spark-token-provider-kafka-0-10_2.13-4.3.0.jar /opt/spark/jars/
ADD --chown=spark:spark --chmod=644 --checksum=sha256:014b4ef36884478a932641818b080c36a8f8e2e92dc771e800c9d2694f4f83d8 \
    ${MAVEN}/org/apache/kafka/kafka-clients/3.9.2/kafka-clients-3.9.2.jar /opt/spark/jars/
ADD --chown=spark:spark --chmod=644 --checksum=sha256:f77a5060d6936a9144023584232f9de3f2248f1abfe156e9d31795f18770674f \
    ${MAVEN}/org/apache/commons/commons-pool2/2.13.1/commons-pool2-2.13.1.jar /opt/spark/jars/

# Writable home and work directory (checkpoints) for the spark user.
USER root
RUN mkdir -p /opt/spark-work && chown spark:spark /opt/spark-work
USER spark
ENV HOME=/opt/spark-work \
    PATH=/opt/spark/bin:${PATH}
