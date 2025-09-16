import os
import boto3
import json

# Initialize clients outside the handler for performance
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table_name = os.environ.get('DYNAMODB_TABLE_NAME')
table = dynamodb.Table(table_name)

def main(event, context):
    """
    This function is triggered by an S3 event. It reads the uploaded text file,
    counts the words, and stores the result in a DynamoDB table.
    """
    print("Received event: " + json.dumps(event, indent=2))

    try:
        # Get bucket and key from the event
        bucket = event['Records'][0]['s3']['bucket']['name']
        key = event['Records'][0]['s3']['object']['key']

        # A simple way to test the DLQ. If a file named "fail.txt" is uploaded,
        # the function will raise an error and fail.
        if "fail.txt" in key:
            raise ValueError("Simulating a processing failure!")

        # Get the file content from S3
        response = s3_client.get_object(Bucket=bucket, Key=key)
        text = response['Body'].read().decode('utf-8')
        
        # Process the text
        word_count = len(text.split())
        
        print(f"File '{key}' has {word_count} words.")

        # Save the result to DynamoDB
        table.put_item(
            Item={
                'fileName': key,
                'wordCount': word_count
            }
        )
        
        return {
            'statusCode': 200,
            'body': json.dumps(f'Successfully processed {key}!')
        }
            
    except Exception as e:
        print(f"Error processing file {key} from bucket {bucket}. Error: {e}")
        # Raising the exception will cause the Lambda invocation to fail.
        # After retries, AWS will send the event to the configured DLQ.
        raise e