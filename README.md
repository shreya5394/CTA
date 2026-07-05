# Claims Triage Automation (CTA)

## Overview
Claims Triage Automation is an intelligent claims processing system built with Dash and Databricks. It provides separate dashboards for policyholders to submit claims and for insurance adjusters to review, triage, and assign claims.

## Features

### Policyholder Portal
- 📝 Submit new insurance claims
- 👀 View claim history and status
- 📊 Track claim progress

### Adjuster Dashboard
- 📋 View all incoming claims
- 🎯 Assign claims to adjusters
- 📈 Analytics and insights with interactive charts
- 🗺️ Geographic claim distribution
- 📊 Claims by type, status, and risk score

## Architecture

### Tech Stack
- **Frontend**: Dash (Plotly) with Bootstrap components
- **Backend**: Databricks SQL Warehouse
- **Database**: Unity Catalog (shreya_mishra.cta schema)
- **Deployment**: Databricks Apps V2

### Database Schema
The application uses the following tables:
- `policyholder` - Policyholder information
- `policy` - Insurance policies
- `incoming_claim` - Claims submitted by policyholders
- `adjuster` - Insurance adjusters
- `claim_assignment` - Claim-to-adjuster assignments
- `claim_triage` - Risk assessment and triage data
- `notification` - System notifications
- `reporting_metrics` - Daily metrics and KPIs

See `schema.sql` for complete DDL.

## Files

```
CTA/
├── app.py                 # Main Dash application
├── requirements.txt       # Python dependencies
├── app.yaml              # Databricks App configuration
├── manifest.yaml         # App manifest
├── schema.sql            # Database schema DDL
└── README.md             # This file
```

## Installation

### Prerequisites
- Databricks workspace with Apps V2 enabled
- Unity Catalog access
- SQL Warehouse

### Setup

1. **Create the database schema**:
   ```sql
   -- Run schema.sql in a Databricks notebook or SQL editor
   ```

2. **Deploy the app**:
   ```bash
   databricks apps create cta
   databricks apps deploy cta
   ```

3. **Access the app**:
   Navigate to your app URL and log in with:
   - **Policyholder**: `email@example.com`
   - **Adjuster**: `firstname.lastname@insurer.com`

## Configuration

The app uses the following Databricks resources:
- **Catalog**: `shreya_mishra`
- **Schema**: `cta`
- **Compute**: Serverless SQL Warehouse (automatically selected)

## Key Features Implemented

### Query Retry Logic
The app includes automatic retry logic (up to 3 attempts) for database queries to handle SQL warehouse startup delays.

### Modern UI
- Custom logo with gradient styling
- Responsive Bootstrap layout
- Interactive Plotly charts
- Dual login cards for different user types

### Adjuster Workflow
- View all claims in a sortable table
- Filter and search functionality
- Assign claims via modal dialog
- Real-time adjuster availability
- Risk score and assignment status columns

## Development

To modify the app:

1. Edit source files in your workspace
2. Redeploy:
   ```bash
   databricks apps deploy cta
   ```

## Troubleshooting

### App Not Available
If you see "App Not Available":
```bash
databricks apps start cta
```

### Data Not Loading
- Check SQL warehouse is running
- Verify Unity Catalog permissions
- Review app logs:
  ```bash
  databricks apps logs cta
  ```

## License
MIT

## Author
Shreya Mishra