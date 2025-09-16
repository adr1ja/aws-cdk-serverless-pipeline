from aws_cdk import (
    aws_iam as iam,
    aws_s3 as s3,
    aws_lambda as _lambda,
    aws_s3_notifications as s3n,
    aws_dynamodb as dynamodb,
    aws_sqs as sqs,
    Stack,
    RemovalPolicy,
    Duration
)
from constructs import Construct

class CdkAdvancedProjectStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # 1. SECURITY: A fine-grained IAM Role for the Lambda function
        # This role follows the Principle of Least Privilege.
        lambda_role = iam.Role(self, "LambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole")
            ]
        )
        #Specific permissions for S3 and DynamoDB will be granted by the resources themselves.

        # 2. ERROR HANDLING: Dead Letter Queue (DLQ) using SQS
        # If the Lambda function fails after retries, the failed event is sent here.
        dead_letter_queue = sqs.Queue(self, "LambdaDLQ",
            retention_period=Duration.days(14)
        )

        # 3. STORAGE: DynamoDB table to store results
        # The table will store the file name (key) and the word count (result).
        results_table = dynamodb.Table(self, "ResultsTable",
            partition_key=dynamodb.Attribute(name="fileName", type=dynamodb.AttributeType.STRING),
            # This is important for cleanup
            removal_policy=RemovalPolicy.DESTROY
        )

        # 4. COMPUTE: Lambda function
        # This function will be triggered by S3 uploads.
        word_counter_lambda = _lambda.Function(self, "WordCounterLambda",
            runtime=_lambda.Runtime.PYTHON_3_9,
            handler="handler.main", # Points to the 'main' function in the 'handler.py' file
            code=_lambda.Code.from_asset("lambda"), # Code is in the 'lambda' directory
            role=lambda_role,
            timeout=Duration.seconds(10),
            environment={
                "DYNAMODB_TABLE_NAME": results_table.table_name
            },
            dead_letter_queue_enabled=True,
            dead_letter_queue=dead_letter_queue
        )

        # 5. DATA INGESTION: S3 bucket
        # Files uploaded here will trigger the Lambda function.
        source_bucket = s3.Bucket(self, "SourceBucket",
            # Also important for cleanup.
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            versioned=True
        )

        # 6. TRIGGER: S3 event notification to trigger the Lambda
        source_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(word_counter_lambda),
            s3.NotificationKeyFilter(suffix=".txt") # Only trigger for .txt files
        )

        # 7. PERMISSIONS: Grant the Lambda function necessary permissions
        # This is more secure than adding broad permissions to the role directly.
        source_bucket.grant_read(word_counter_lambda)
        results_table.grant_write_data(word_counter_lambda)