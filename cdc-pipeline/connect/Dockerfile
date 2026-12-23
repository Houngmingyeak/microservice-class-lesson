FROM quay.io/debezium/connect:2.5

# Install MongoDB Kafka Connector (Sink) for Pipeline 3
ENV KAFKA_CONNECT_MONGODB_DIR=$KAFKA_CONNECT_PLUGINS_DIR/kafka-connect-mongodb

RUN mkdir -p $KAFKA_CONNECT_MONGODB_DIR && \
    cd /tmp && \
    curl -sL https://search.maven.org/remotecontent?filepath=org/mongodb/kafka/mongo-kafka-connect/1.13.1/mongo-kafka-connect-1.13.1-all.jar \
      -o $KAFKA_CONNECT_MONGODB_DIR/mongo-kafka-connect-1.13.1-all.jar

# Install Oracle JDBC Driver for Debezium Oracle Connector (Pipeline 1 & 5)
RUN cd /tmp && \
    curl -sL https://repo1.maven.org/maven2/com/oracle/database/jdbc/ojdbc8/19.21.0.0/ojdbc8-19.21.0.0.jar \
      -o $KAFKA_CONNECT_PLUGINS_DIR/debezium-connector-oracle/ojdbc8.jar
