#!/bin/bash

# Wait for LocalStack to be ready
until curl -s http://localhost:4566/_localstack/health | grep -q '"sqs": "available"'; do
  echo "Waiting for LocalStack SQS to be ready..."
  sleep 2
done

# Initialize SQS queues in LocalStack
echo "Creating SQS queues..."
awslocal sqs create-queue --queue-name default-queue --region us-east-1 2>/dev/null || echo "default-queue already exists"
awslocal sqs create-queue --queue-name priority-queue --region us-east-1 2>/dev/null || echo "priority-queue already exists"

echo "SQS queues initialized successfully"
