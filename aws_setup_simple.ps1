# AWS Infrastructure Setup Script for BTSC Error Reporting
# This script creates the necessary AWS resources for error reporting

param(
    [Parameter(Mandatory=$true)]
    [string]$EmailAddress,
    
    [Parameter(Mandatory=$false)]
    [string]$Region = "us-east-1",
    
    [Parameter(Mandatory=$false)]
    [string]$FunctionName = "universal-error-reporter",
    
    [Parameter(Mandatory=$false)]
    [string]$Profile = "prod-account"
)

Write-Host "Setting up AWS infrastructure for BTSC Error Reporting..." -ForegroundColor Green
Write-Host "Email: $EmailAddress" -ForegroundColor Yellow
Write-Host "Region: $Region" -ForegroundColor Yellow
Write-Host "Function: $FunctionName" -ForegroundColor Yellow
Write-Host "AWS Profile: $Profile" -ForegroundColor Yellow
Write-Host ""

# Check if AWS CLI is installed
try {
    $awsVersion = aws --version 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "AWS CLI not found"
    }
    Write-Host "AWS CLI found: $awsVersion" -ForegroundColor Green
} catch {
    Write-Host "AWS CLI not found. Please install AWS CLI first." -ForegroundColor Red
    Write-Host "Download from: https://aws.amazon.com/cli/" -ForegroundColor Yellow
    exit 1
}

# Check AWS credentials
try {
    $awsIdentity = aws sts get-caller-identity --profile $Profile 2>$null | ConvertFrom-Json
    Write-Host "AWS credentials configured for account: $($awsIdentity.Account) (Profile: $Profile)" -ForegroundColor Green
} catch {
    Write-Host "AWS credentials not configured for profile '$Profile'. Please run 'aws configure --profile $Profile' first." -ForegroundColor Red
    exit 1
}

Write-Host ""

# Step 1: Create SNS Topic
Write-Host "Creating SNS topic..." -ForegroundColor Cyan
try {
    $topicResponse = aws sns create-topic --name "error-notifications" --region $Region --profile $Profile 2>$null | ConvertFrom-Json
    $topicArn = $topicResponse.TopicArn
    Write-Host "SNS topic created: $topicArn" -ForegroundColor Green
} catch {
    Write-Host "Failed to create SNS topic: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Step 2: Subscribe email to SNS topic
Write-Host "Subscribing email to SNS topic..." -ForegroundColor Cyan
try {
    $subscriptionResponse = aws sns subscribe --topic-arn $topicArn --protocol email --endpoint $EmailAddress --region $Region --profile $Profile 2>$null | ConvertFrom-Json
    $subscriptionArn = $subscriptionResponse.SubscriptionArn
    Write-Host "Email subscription created: $subscriptionArn" -ForegroundColor Green
    Write-Host "Please check your email and confirm the subscription!" -ForegroundColor Yellow
} catch {
    Write-Host "Failed to subscribe email: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Step 3: Create IAM Role for Lambda
Write-Host "Creating IAM role for Lambda..." -ForegroundColor Cyan

$trustPolicy = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Principal = @{
                Service = "lambda.amazonaws.com"
            }
            Action = "sts:AssumeRole"
        }
    )
} | ConvertTo-Json -Depth 10

$trustPolicyFile = "trust-policy.json"
# Write JSON without BOM to avoid AWS CLI parsing issues
[System.IO.File]::WriteAllText((Resolve-Path .).Path + "\" + $trustPolicyFile, $trustPolicy, [System.Text.UTF8Encoding]::new($false))

try {
    $roleOutput = aws iam create-role --role-name "btsc-error-reporter-role" --assume-role-policy-document file://$trustPolicyFile --region $Region --profile $Profile 2>&1
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Role creation failed. Error:" -ForegroundColor Red
        Write-Host $roleOutput -ForegroundColor Red
        # Role might already exist, try to get it
        Write-Host "Trying to get existing role..." -ForegroundColor Yellow
        $roleOutput = aws iam get-role --role-name "btsc-error-reporter-role" --region $Region --profile $Profile 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Failed to get/create IAM role. Error:" -ForegroundColor Red
            Write-Host $roleOutput -ForegroundColor Red
            Write-Host "`nThe AWS profile '$Profile' does not have IAM permissions to create roles." -ForegroundColor Red
            Write-Host "Please use a profile with IAM permissions or have an admin create the role first." -ForegroundColor Yellow
            Remove-Item $trustPolicyFile -ErrorAction SilentlyContinue
            exit 1
        }
    }
    
    $roleResponse = $roleOutput | ConvertFrom-Json
    $roleArn = $roleResponse.Role.Arn
    Write-Host "IAM role created/found: $roleArn" -ForegroundColor Green
} catch {
    Write-Host "Failed to create/get IAM role: $($_.Exception.Message)" -ForegroundColor Red
    Remove-Item $trustPolicyFile -ErrorAction SilentlyContinue
    exit 1
}

# Step 4: Attach policies to role
Write-Host "Attaching policies to IAM role..." -ForegroundColor Cyan

# Basic Lambda execution policy
aws iam attach-role-policy --role-name "btsc-error-reporter-role" --policy-arn "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole" --region $Region --profile $Profile 2>$null

# SNS publish policy
$snsPolicy = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Action = @(
                "sns:Publish"
            )
            Resource = $topicArn
        }
    )
} | ConvertTo-Json -Depth 10

$snsPolicyFile = "sns-policy.json"
# Write JSON without BOM to avoid AWS CLI parsing issues
[System.IO.File]::WriteAllText((Resolve-Path .).Path + "\" + $snsPolicyFile, ($snsPolicy | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))

aws iam put-role-policy --role-name "btsc-error-reporter-role" --policy-name "SNSPublishPolicy" --policy-document file://$snsPolicyFile --region $Region --profile $Profile 2>$null

Write-Host "Policies attached to IAM role" -ForegroundColor Green

# Clean up policy files
Remove-Item $trustPolicyFile -ErrorAction SilentlyContinue
Remove-Item $snsPolicyFile -ErrorAction SilentlyContinue

# Step 5: Create deployment package
Write-Host "Creating Lambda deployment package..." -ForegroundColor Cyan

$deploymentDir = "lambda-deployment"
if (Test-Path $deploymentDir) {
    Remove-Item $deploymentDir -Recurse -Force
}
New-Item -ItemType Directory -Path $deploymentDir | Out-Null

# Copy handler and requirements
Copy-Item "lambda/error_reporter/handler.py" "$deploymentDir/"
Copy-Item "lambda/error_reporter/requirements.txt" "$deploymentDir/"

# Install dependencies
Set-Location $deploymentDir
pip install -r requirements.txt -t . --quiet
Set-Location ..

# Create zip file
$zipFile = "btsc-error-reporter.zip"
if (Test-Path $zipFile) {
    Remove-Item $zipFile -Force
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($deploymentDir, $zipFile)

Write-Host "Deployment package created: $zipFile" -ForegroundColor Green

# Step 6: Create Lambda function
Write-Host "Creating Lambda function..." -ForegroundColor Cyan

# Wait a moment for IAM role to propagate
Start-Sleep -Seconds 10

try {
    $lambdaOutput = aws lambda create-function `
        --function-name $FunctionName `
        --runtime python3.11 `
        --role $roleArn `
        --handler handler.lambda_handler `
        --zip-file fileb://$zipFile `
        --timeout 30 `
        --memory-size 128 `
        --region $Region `
        --profile $Profile 2>&1
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Lambda creation failed. Error output:" -ForegroundColor Red
        Write-Host $lambdaOutput -ForegroundColor Red
        throw "Lambda creation failed with exit code $LASTEXITCODE"
    }
    
    $functionResponse = $lambdaOutput | ConvertFrom-Json
    $functionArn = $functionResponse.FunctionArn
    Write-Host "Lambda function created: $functionArn" -ForegroundColor Green
} catch {
    Write-Host "Failed to create Lambda function: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "This might be because the function already exists. Trying to update..." -ForegroundColor Yellow
    
    # Try to update existing function
    try {
        aws lambda update-function-code --function-name $FunctionName --zip-file fileb://$zipFile --region $Region --profile $Profile 2>$null | Out-Null
        Write-Host "Lambda function updated" -ForegroundColor Green
    } catch {
        Write-Host "Failed to update Lambda function: $($_.Exception.Message)" -ForegroundColor Red
        exit 1
    }
}

# Step 7: Create Function URL
Write-Host "Creating Lambda Function URL..." -ForegroundColor Cyan

try {
    # Create CORS config file
    $corsConfig = @{
        AllowCredentials = $false
        AllowHeaders = @("content-type")
        AllowMethods = @("POST", "OPTIONS")
        AllowOrigins = @("*")
    } | ConvertTo-Json -Compress
    $corsFile = "cors-config.json"
    [System.IO.File]::WriteAllText((Resolve-Path .).Path + "\" + $corsFile, $corsConfig, [System.Text.UTF8Encoding]::new($false))
    
    $urlResponse = aws lambda create-function-url-config `
        --function-name $FunctionName `
        --auth-type NONE `
        --cors file://$corsFile `
        --region $Region `
        --profile $Profile 2>&1
    
    if ($LASTEXITCODE -ne 0) {
        # Try without CORS if CORS fails
        Write-Host "CORS configuration failed, creating URL without CORS..." -ForegroundColor Yellow
        $urlResponse = aws lambda create-function-url-config `
            --function-name $FunctionName `
            --auth-type NONE `
            --region $Region `
            --profile $Profile 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Function URL creation failed"
        }
    }
    
    $urlResponse = $urlResponse | ConvertFrom-Json
    
    $functionUrl = $urlResponse.FunctionUrl
    Write-Host "Lambda Function URL created: $functionUrl" -ForegroundColor Green
} catch {
    Write-Host "Failed to create Function URL: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Trying to get existing URL..." -ForegroundColor Yellow
    
    try {
        $urlResponse = aws lambda get-function-url-config --function-name $FunctionName --region $Region --profile $Profile 2>$null | ConvertFrom-Json
        $functionUrl = $urlResponse.FunctionUrl
        Write-Host "Found existing Function URL: $functionUrl" -ForegroundColor Green
    } catch {
        Write-Host "Could not get Function URL" -ForegroundColor Red
        exit 1
    }
}

# Step 8: Set environment variable for SNS topic ARN
Write-Host "Setting environment variables..." -ForegroundColor Cyan

try {
    aws lambda update-function-configuration `
        --function-name $FunctionName `
        --environment Variables="{SNS_TOPIC_ARN=$topicArn}" `
        --region $Region `
        --profile $Profile 2>$null | Out-Null
    Write-Host "Environment variables set" -ForegroundColor Green
} catch {
    Write-Host "Failed to set environment variables: $($_.Exception.Message)" -ForegroundColor Red
}

# Cleanup
Write-Host "Cleaning up temporary files..." -ForegroundColor Cyan
Remove-Item $deploymentDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $zipFile -Force -ErrorAction SilentlyContinue
Remove-Item "cors-config.json" -Force -ErrorAction SilentlyContinue

# Summary
Write-Host ""
Write-Host "AWS Infrastructure Setup Complete!" -ForegroundColor Green
Write-Host "=" * 50
Write-Host "SNS Topic ARN: $topicArn" -ForegroundColor Yellow
Write-Host "Lambda Function: $FunctionName" -ForegroundColor Yellow
Write-Host "Function URL: $functionUrl" -ForegroundColor Yellow
Write-Host "Email: $EmailAddress" -ForegroundColor Yellow
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "1. Check your email and confirm the SNS subscription" -ForegroundColor White
Write-Host "2. Save the Function URL: $functionUrl" -ForegroundColor White
Write-Host "3. Test the Lambda function using the test script" -ForegroundColor White
Write-Host "4. Integrate error reporting into your Streamlit app" -ForegroundColor White
Write-Host ""
Write-Host "To test the setup, run:" -ForegroundColor Cyan
Write-Host "python test_lambda.py --url `"$functionUrl`"" -ForegroundColor White