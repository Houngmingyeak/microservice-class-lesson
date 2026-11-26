FROM quay.io/debezium/connect:2.5

# Install MongoDB Kafka Connector (Sink) for Pipeline 3
ENV KAFKA_CONNECT_MONGODB_DIR=$KAFKA_CONNECT_PLUGINS_DIR/kafka-connect-mongodb

RUN mkdir -p $KAFKA_CONNECT_MONGODB_DIR && \
    cd /tmp && \
    curl -sL https://search.maven.org/remotecontent?filepath=org/mongodb/kafka/mongo-kafka-connect/1.13.1/mongo-kafka-connect-1.13.1-all.jar \
      -o $KAFKA_CONNECT_MONGODB_DIR/mongo-kafka-connect-1.13.1-all.jar
