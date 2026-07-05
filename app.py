import pandas as pd
from dash import Dash, dcc, html, Input, Output, State, callback_context, ALL, ALL
import dash_bootstrap_components as dbc
from databricks.sdk import WorkspaceClient
import os
from datetime import datetime
import plotly.express as px
import plotly.graph_objects as go

# Initialize the Dash app with Bootstrap styling and custom CSS
dash_app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP], suppress_callback_exceptions=True)

# Add custom CSS for logo as an external stylesheet
dash_app.index_string = '''
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <style>
            .modern-insurance-logo {
                display: inline-flex;
                align-items: center;
                gap: 12px;
            }
            .logo-icon {
                width: 48px;
                height: 48px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border-radius: 8px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 24px;
                color: white;
                font-weight: bold;
                box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            }
            .logo-icon-small {
                width: 36px;
                height: 36px;
                font-size: 18px;
            }
            .logo-text {
                display: flex;
                flex-direction: column;
                line-height: 1.2;
            }
            .logo-modern {
                font-size: 24px;
                font-weight: 700;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
                letter-spacing: -0.5px;
            }
            .logo-modern-small {
                font-size: 18px;
            }
            .logo-insurance {
                font-size: 18px;
                font-weight: 400;
                color: #6b7280;
                margin-top: -2px;
            }
            .logo-insurance-small {
                font-size: 14px;
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
'''

def create_logo(size='large'):
    """Create Modern Insurance logo component"""
    icon_class = 'logo-icon' if size == 'large' else 'logo-icon logo-icon-small'
    modern_class = 'logo-modern' if size == 'large' else 'logo-modern logo-modern-small'
    insurance_class = 'logo-insurance' if size == 'large' else 'logo-insurance logo-insurance-small'
    
    return html.Div([
        html.Div('MI', className=icon_class),
        html.Div([
            html.Div('Modern', className=modern_class),
            html.Div('Insurance', className=insurance_class)
        ], className='logo-text')
    ], className='modern-insurance-logo')

# Initialize Workspace Client
w = WorkspaceClient()

def execute_query(query, max_retries=3):
    """Execute SQL query using Databricks SDK with retry logic"""
    for attempt in range(max_retries):
        try:
            # Get default warehouse from environment or use first available
            warehouses = list(w.warehouses.list())
            if not warehouses:
                print("ERROR: No warehouses available")
                return pd.DataFrame()
            
            warehouse_id = warehouses[0].id
            
            result = w.statement_execution.execute_statement(
                warehouse_id=warehouse_id,
                statement=query,
                catalog='shreya_mishra',
                schema='cta',
                wait_timeout='50s'  # Maximum allowed timeout
            )
            
            # Convert to DataFrame
            if result.result and result.result.data_array:
                columns = [col.name for col in result.manifest.schema.columns] if result.manifest and result.manifest.schema else []
                df = pd.DataFrame(result.result.data_array, columns=columns)
                print(f"Query succeeded on attempt {attempt + 1}: returned {len(df)} rows")
                return df
            print(f"Query returned no data on attempt {attempt + 1} (result.result or data_array is None)")
            if attempt < max_retries - 1:
                print(f"Retrying... ({attempt + 2}/{max_retries})")
                import time
                time.sleep(2)  # Wait 2 seconds before retry
            else:
                return pd.DataFrame()
        except Exception as e:
            print(f"Query error on attempt {attempt + 1}: {type(e).__name__}: {e}")
            if attempt < max_retries - 1:
                print(f"Retrying... ({attempt + 2}/{max_retries})")
                import time
                time.sleep(2)
            else:
                import traceback
                traceback.print_exc()
                return pd.DataFrame()
    
    return pd.DataFrame()

# Query helper functions
def get_policyholder_by_email(email):
    """Fetch policyholder information by email"""
    query = f"""
        SELECT policyholder_id, first_name, last_name, email_address, phone_number, mailing_address
        FROM shreya_mishra.cta.policyholder
        WHERE email_address = '{email}'
    """
    try:
        print(f"Querying for email: {email}")
        df = execute_query(query)
        print(f"Query returned {len(df)} rows")
        if not df.empty:
            row = df.iloc[0]
            result = {
                'user_type': 'policyholder',
                'policyholder_id': str(row['policyholder_id']),
                'first_name': str(row['first_name']),
                'last_name': str(row['last_name']),
                'email_address': str(row['email_address']),
                'phone_number': str(row['phone_number']),
                'mailing_address': str(row['mailing_address'])
            }
            print(f"Found policyholder: {result['first_name']} {result['last_name']}")
            return result
        print("No policyholder found")
        return None
    except Exception as e:
        print(f"Error in get_policyholder_by_email: {e}")
        import traceback
        traceback.print_exc()
        return None

def get_adjuster_by_email(email):
    """Fetch adjuster information by email (derived from name)"""
    # Email format: firstname.lastname@insurer.com
    # Extract name from email
    try:
        if '@' not in email:
            return None
        
        name_part = email.split('@')[0]
        first_name = name_part.split('.')[0].title() if '.' in name_part else name_part.title()
        last_name = name_part.split('.')[1].title() if '.' in name_part and len(name_part.split('.')) > 1 else ''
        
        # Try to find adjuster by name
        if last_name:
            search_name = f"{first_name} {last_name}"
        else:
            search_name = first_name
        
        query = f"""
            SELECT adjuster_id, adjuster_name, department, skill_level, workload_capacity, active_status
            FROM shreya_mishra.cta.adjuster
            WHERE LOWER(adjuster_name) LIKE LOWER('%{search_name}%')
            AND active_status = true
        """
        print(f"Querying for adjuster with name like: {search_name}")
        df = execute_query(query)
        print(f"Query returned {len(df)} rows")
        
        if not df.empty:
            row = df.iloc[0]
            result = {
                'user_type': 'adjuster',
                'adjuster_id': str(row['adjuster_id']),
                'adjuster_name': str(row['adjuster_name']),
                'first_name': str(row['adjuster_name']).split()[0],
                'last_name': str(row['adjuster_name']).split()[-1] if len(str(row['adjuster_name']).split()) > 1 else '',
                'department': str(row['department']),
                'skill_level': str(row['skill_level']),
                'workload_capacity': int(row['workload_capacity']),
                'email_address': email
            }
            print(f"Found adjuster: {result['adjuster_name']}")
            return result
        print("No adjuster found")
        return None
    except Exception as e:
        print(f"Error in get_adjuster_by_email: {e}")
        import traceback
        traceback.print_exc()
        return None

def get_claims_for_policyholder(policyholder_id):
    """Fetch all claims for a policyholder"""
    query = f"""
        SELECT claim_id, claim_number, policy_id, date_reported, date_of_loss, 
               claim_type, claimed_amount, loss_description, claim_status
        FROM shreya_mishra.cta.incoming_claim
        WHERE policyholder_id = '{policyholder_id}'
        ORDER BY date_reported DESC
    """
    df = execute_query(query)
    # Convert claimed_amount to numeric if it exists
    if not df.empty and 'claimed_amount' in df.columns:
        df['claimed_amount'] = pd.to_numeric(df['claimed_amount'], errors='coerce').fillna(0)
    return df

def get_all_claims():
    """Fetch all claims for adjuster view"""
    print("get_all_claims() called - fetching all claims with adjuster assignments")
    query = """
        SELECT 
            c.claim_id, 
            c.claim_number, 
            c.policy_id, 
            c.policyholder_id,
            CONCAT(p.first_name, ' ', p.last_name) as policyholder_name,
            p.mailing_address,
            c.date_reported, 
            c.date_of_loss, 
            c.claim_type, 
            c.claimed_amount, 
            c.loss_description, 
            c.claim_status,
            a.adjuster_name as assigned_adjuster
        FROM shreya_mishra.cta.incoming_claim c
        LEFT JOIN shreya_mishra.cta.policyholder p ON c.policyholder_id = p.policyholder_id
        LEFT JOIN shreya_mishra.cta.adjuster a ON c.assigned_adjuster_id = a.adjuster_id
        ORDER BY c.date_reported DESC
    """
    df = execute_query(query)
    print(f"get_all_claims() returning {len(df)} claims")
    # Convert claimed_amount to numeric if it exists
    if not df.empty and 'claimed_amount' in df.columns:
        df['claimed_amount'] = pd.to_numeric(df['claimed_amount'], errors='coerce').fillna(0)
    # Extract state from mailing_address (format: "address, city, STATE")
    if not df.empty and 'mailing_address' in df.columns:
        df['state'] = df['mailing_address'].str.extract(r',\s*([A-Z]{2})\s*$')
    return df

def insert_new_claim(policyholder_id, policy_id, claim_type, claimed_amount, loss_description, date_of_loss):
    """Insert a new claim into the database"""
    try:
        # Generate claim number and ID
        claim_number = f"CLM-{datetime.now().strftime('%Y%m%d')}-{pd.Timestamp.now().value % 1000}"
        claim_id = f"CL{pd.Timestamp.now().value}"
        
        # Format date for SQL TIMESTAMP (YYYY-MM-DD HH:MM:SS)
        date_reported_sql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Escape single quotes in description
        loss_description_safe = loss_description.replace("'", "''")
        
        query = f"""
            INSERT INTO shreya_mishra.cta.incoming_claim 
            (claim_id, claim_number, policy_id, policyholder_id, date_reported, date_of_loss,
             claim_type, claimed_amount, loss_description, claim_status)
            VALUES (
                '{claim_id}', 
                '{claim_number}', 
                '{policy_id}', 
                '{policyholder_id}', 
                CAST('{date_reported_sql}' AS TIMESTAMP), 
                CAST('{date_of_loss}' AS DATE), 
                '{claim_type}', 
                CAST({claimed_amount} AS DECIMAL(12,2)), 
                '{loss_description_safe}', 
                'New'
            )
        """
        print(f"Submitting claim {claim_number} for policyholder {policyholder_id}")
        result = execute_query(query)
        print(f"Claim inserted successfully: {claim_number}")
        return claim_number
    except Exception as e:
        print(f"Error inserting claim: {e}")
        import traceback
        traceback.print_exc()
        raise

# Layout components
def create_login_page():
    return html.Div([
        dbc.Container([
            # Logo and Title
            dbc.Row([
                dbc.Col([
                    html.Div([
                        # Modern Insurance Logo
                        html.Div(create_logo('large'), style={
                            'display': 'flex',
                            'justifyContent': 'center',
                            'marginBottom': '30px',
                            'marginTop': '20px'
                        }),
                        html.H2("Claims Triage Automation", className="text-center mb-2", style={'fontWeight': 'bold'}),
                        html.P("Intelligent Claims Processing System", className="text-center text-muted mb-5")
                    ])
                ], width=12)
            ], className="mt-5"),
        
        # Two login cards side by side
        dbc.Row([
            # Policyholder Login
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span("👤 ", style={'fontSize': '24px'}),
                            html.Span("Policyholder Login", style={'fontSize': '18px', 'fontWeight': 'bold'})
                        ])
                    ], className="bg-primary text-white"),
                    dbc.CardBody([
                        dbc.Label("Email Address"),
                        dbc.Input(
                            id="policyholder-email",
                            type="email",
                            placeholder="your.email@example.com",
                            className="mb-3"
                        ),
                        html.Div(id="policyholder-login-error", className="text-danger mb-3", style={'minHeight': '24px'}),
                        dbc.Button(
                            "Login as Policyholder",
                            id="policyholder-login-button",
                            color="primary",
                            className="w-100"
                        ),
                        html.Hr(className="my-3"),
                        html.P([
                            html.Small("Example: "),
                            html.Small("james.young26@example.com", className="text-muted font-monospace")
                        ], className="mb-0")
                    ])
                ], className="shadow-sm")
            ], md=6, className="mb-4"),
            
            # Adjuster Login
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.Div([
                            html.Span("🏢 ", style={'fontSize': '24px'}),
                            html.Span("Insurer Login", style={'fontSize': '18px', 'fontWeight': 'bold'})
                        ])
                    ], className="bg-success text-white"),
                    dbc.CardBody([
                        dbc.Label("Email Address"),
                        dbc.Input(
                            id="adjuster-email",
                            type="email",
                            placeholder="firstname.lastname@insurer.com",
                            className="mb-3"
                        ),
                        html.Div(id="adjuster-login-error", className="text-danger mb-3", style={'minHeight': '24px'}),
                        dbc.Button(
                            "Login as Adjuster",
                            id="adjuster-login-button",
                            color="success",
                            className="w-100"
                        ),
                        html.Hr(className="my-3"),
                        html.P([
                            html.Small("Example: "),
                            html.Small("susan.white@insurer.com", className="text-muted font-monospace")
                        ], className="mb-0")
                    ])
                ], className="shadow-sm")
            ], md=6, className="mb-4")
        ], justify="center", className="mx-auto", style={'maxWidth': '900px'})
    ], fluid=True, style={'backgroundColor': '#f8f9fa', 'minHeight': '100vh'})
    ])

def create_dashboard(policyholder_info, claims_df):
    return html.Div([
        dbc.Container([
            # Header with Logo
            dbc.Row([
                dbc.Col([
                    html.Div([
                        create_logo('small'),
                        html.Span(" Claims Triage Automation", style={'fontSize': '20px', 'fontWeight': 'bold', 'marginLeft': '15px', 'verticalAlign': 'middle'})
                    ], style={'display': 'flex', 'alignItems': 'center'})
                ], width=8),
                dbc.Col([
                    dbc.Button("Logout", id="logout-button", color="secondary", size="sm", className="float-end")
                ], width=4)
            ], className="mb-2 mt-3"),
            dbc.Row([
                dbc.Col([
                    html.H3("Policyholder Dashboard", className="mb-0"),
                    html.P(f"Welcome, {policyholder_info['first_name']} {policyholder_info['last_name']}", 
                           className="text-muted")
                ], width=12)
            ], className="mb-4"),
        
        # Summary cards
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H4(len(claims_df), className="text-primary"),
                        html.P("Total Claims", className="mb-0")
                    ])
                ])
            ], width=3),
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H4(len(claims_df[claims_df['claim_status'].isin(['New', 'Triaged', 'Assigned'])]) if len(claims_df) > 0 else 0, 
                                className="text-warning"),
                        html.P("Active Claims", className="mb-0")
                    ])
                ])
            ], width=3),
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H4(len(claims_df[claims_df['claim_status'] == 'Closed']) if len(claims_df) > 0 else 0, 
                                className="text-success"),
                        html.P("Closed Claims", className="mb-0")
                    ])
                ])
            ], width=3),
            dbc.Col([
                dbc.Card([
                    dbc.CardBody([
                        html.H4(
                            f"${float(claims_df['claimed_amount'].sum()):,.2f}" if len(claims_df) > 0 and 'claimed_amount' in claims_df.columns else "$0.00", 
                            className="text-info"
                        ),
                        html.P("Total Claimed", className="mb-0")
                    ])
                ])
            ], width=3)
        ], className="mb-4"),
        
        # File new claim button
        dbc.Row([
            dbc.Col([
                dbc.Button("+ File New Claim", id="open-claim-modal", color="primary", className="mb-3")
            ])
        ]),
        
        # Claims table
        dbc.Row([
            dbc.Col([
                html.H4("Your Claims", className="mb-3"),
                dbc.Table.from_dataframe(
                    claims_df[['claim_number', 'claim_type', 'date_reported', 'claimed_amount', 'claim_status']].rename(columns={
                        'claim_number': 'Claim Number',
                        'claim_type': 'Type',
                        'date_reported': 'Date Reported',
                        'claimed_amount': 'Amount',
                        'claim_status': 'Status'
                    }) if len(claims_df) > 0 else pd.DataFrame(),
                    striped=True,
                    bordered=True,
                    hover=True,
                    responsive=True
                ) if len(claims_df) > 0 else html.P("No claims found. File your first claim above.", className="text-muted")
            ])
        ]),
        
        # Modal for filing new claim
        dbc.Modal([
            dbc.ModalHeader(dbc.ModalTitle("File New Claim")),
            dbc.ModalBody([
                dbc.Label("Policy ID"),
                dbc.Input(id="new-claim-policy-id", placeholder="Enter Policy ID", className="mb-3"),
                
                dbc.Label("Claim Type"),
                dcc.Dropdown(
                    id="new-claim-type",
                    options=[
                        {'label': 'Auto', 'value': 'Auto'},
                        {'label': 'Property', 'value': 'Property'},
                        {'label': 'Liability', 'value': 'Liability'}
                    ],
                    placeholder="Select claim type",
                    className="mb-3"
                ),
                
                dbc.Label("Date of Loss"),
                dbc.Input(id="new-claim-date-loss", type="date", className="mb-3"),
                
                dbc.Label("Claimed Amount ($)"),
                dbc.Input(id="new-claim-amount", type="number", placeholder="0.00", className="mb-3"),
                
                dbc.Label("Loss Description"),
                dbc.Textarea(id="new-claim-description", placeholder="Describe what happened...", 
                            style={'height': '100px'}, className="mb-3"),
                
                html.Div(id="claim-submit-feedback", className="text-danger mb-3")
            ]),
            dbc.ModalFooter([
                dbc.Button("Cancel", id="close-claim-modal", color="secondary", className="me-2"),
                dbc.Button("Submit Claim", id="submit-claim-button", color="primary")
            ])
        ], id="claim-modal", size="lg", is_open=False)
    ], fluid=True)
    ])

# Visualization helper functions
def create_claims_by_type_chart(claims_df):
    """Bar chart of claims by type"""
    if len(claims_df) == 0:
        return go.Figure().update_layout(title="Claims by Type", template="plotly_white")
    
    type_counts = claims_df['claim_type'].value_counts().reset_index()
    type_counts.columns = ['Type', 'Count']
    
    fig = px.bar(type_counts, x='Type', y='Count', 
                 title='Claims by Type',
                 color='Type',
                 color_discrete_map={'Auto': '#1f77b4', 'Property': '#ff7f0e', 'Liability': '#2ca02c'})
    fig.update_layout(showlegend=False, template="plotly_white", height=500)
    return fig

def create_claims_by_status_chart(claims_df):
    """Pie chart of claims by status"""
    if len(claims_df) == 0:
        return go.Figure().update_layout(title="Claims by Status", template="plotly_white")
    
    status_counts = claims_df['claim_status'].value_counts().reset_index()
    status_counts.columns = ['Status', 'Count']
    
    fig = px.pie(status_counts, names='Status', values='Count',
                 title='Claims by Status',
                 color_discrete_sequence=px.colors.qualitative.Set3)
    fig.update_layout(template="plotly_white", height=500)
    return fig

def create_claims_timeline_chart(claims_df):
    """Timeline of claims reported over time"""
    if len(claims_df) == 0 or 'date_reported' not in claims_df.columns:
        return go.Figure().update_layout(title="Claims Timeline", template="plotly_white")
    
    # Convert date_reported to datetime and extract date only
    claims_df['report_date'] = pd.to_datetime(claims_df['date_reported']).dt.date
    timeline = claims_df.groupby('report_date').size().reset_index(name='Count')
    
    fig = px.bar(timeline, x='report_date', y='Count',
                 title='Claims Reported Over Time',
                 labels={'report_date': 'Date', 'Count': 'Number of Claims'})
    fig.update_layout(template="plotly_white", height=500, xaxis_title="Date")
    return fig

def create_amount_distribution_chart(claims_df):
    """Box plot of claim amounts by type"""
    if len(claims_df) == 0 or 'claimed_amount' not in claims_df.columns:
        return go.Figure().update_layout(title="Claim Amount Distribution", template="plotly_white")
    
    fig = px.box(claims_df, x='claim_type', y='claimed_amount',
                 title='Claim Amount Distribution by Type',
                 labels={'claim_type': 'Claim Type', 'claimed_amount': 'Amount ($)'},
                 color='claim_type',
                 color_discrete_map={'Auto': '#1f77b4', 'Property': '#ff7f0e', 'Liability': '#2ca02c'})
    fig.update_layout(showlegend=False, template="plotly_white", height=550)
    return fig

def create_location_heatmap(claims_df):
    """Choropleth map of claims by state"""
    if len(claims_df) == 0 or 'state' not in claims_df.columns:
        return go.Figure().update_layout(title="Claims by State", template="plotly_white")
    
    state_counts = claims_df['state'].value_counts().reset_index()
    state_counts.columns = ['State', 'Count']
    
    fig = px.choropleth(state_counts,
                        locations='State',
                        locationmode='USA-states',
                        color='Count',
                        scope='usa',
                        title='Claims Distribution by State',
                        color_continuous_scale='Viridis')
    fig.update_layout(template="plotly_white", height=550)
    return fig

def create_sankey_diagram(claims_df):
    """Sankey diagram showing claim type to status flow"""
    if len(claims_df) == 0:
        return go.Figure().update_layout(title="Claim Flow (Type → Status)", template="plotly_white")
    
    # Create flow from claim_type to claim_status
    flow_data = claims_df.groupby(['claim_type', 'claim_status']).size().reset_index(name='count')
    
    # Create unique node lists
    types = claims_df['claim_type'].unique().tolist()
    statuses = claims_df['claim_status'].unique().tolist()
    all_nodes = types + statuses
    
    # Create source and target indices
    source_idx = [all_nodes.index(row['claim_type']) for _, row in flow_data.iterrows()]
    target_idx = [all_nodes.index(row['claim_status']) for _, row in flow_data.iterrows()]
    values = flow_data['count'].tolist()
    
    # Color scheme
    node_colors = ['#1f77b4'] * len(types) + ['#ff7f0e'] * len(statuses)
    
    fig = go.Figure(data=[go.Sankey(
        node=dict(
            pad=15,
            thickness=20,
            line=dict(color='black', width=0.5),
            label=all_nodes,
            color=node_colors
        ),
        link=dict(
            source=source_idx,
            target=target_idx,
            value=values
        )
    )])
    
    fig.update_layout(title='Claim Flow: Type → Status', template="plotly_white", height=600)
    return fig

def calculate_risk_score(claim_type, claimed_amount, claim_status):
    """Calculate risk score (1-10) based on claim characteristics"""
    score = 5  # Base score
    
    # Adjust by claim type (higher risk types)
    if claim_type == 'Liability':
        score += 2
    elif claim_type == 'Property':
        score += 1
    
    # Adjust by amount
    if claimed_amount > 100000:
        score += 3
    elif claimed_amount > 50000:
        score += 2
    elif claimed_amount > 20000:
        score += 1
    
    # Adjust by status (new claims need more attention)
    if claim_status == 'New':
        score += 1
    elif claim_status == 'Escalated':
        score += 2
    
    # Cap at 10
    return min(score, 10)

def create_adjuster_dashboard(adjuster_info, claims_df):
    """Create dashboard for insurance adjusters"""
    return html.Div([
        dbc.Container([
            # Header with Logo
            dbc.Row([
                dbc.Col([
                    html.Div([
                        create_logo('small'),
                        html.Span(" Claims Triage Automation", style={'fontSize': '20px', 'fontWeight': 'bold', 'marginLeft': '15px', 'verticalAlign': 'middle'})
                    ], style={'display': 'flex', 'alignItems': 'center'})
                ], width=8),
                dbc.Col([
                    dbc.Button("Logout", id="logout-button", color="secondary", size="sm", className="float-end")
                ], width=4)
            ], className="mb-2 mt-3"),
            dbc.Row([
                dbc.Col([
                    html.H3("Adjuster Dashboard", className="mb-0"),
                    html.P([
                        f"Welcome, {adjuster_info['adjuster_name']} ",
                        html.Span(f"({adjuster_info['skill_level']} Adjuster)", className="badge bg-success")
                    ], className="text-muted")
                ], width=12)
            ], className="mb-4"),
            
            # Summary cards
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4(len(claims_df), className="text-primary"),
                            html.P("Total Claims", className="mb-0")
                        ])
                    ])
                ], width=3),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4(len(claims_df[claims_df['claim_status'] == 'New']) if len(claims_df) > 0 else 0, 
                                    className="text-warning"),
                            html.P("New Claims", className="mb-0")
                        ])
                    ])
                ], width=3),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4(len(claims_df[claims_df['claim_status'].isin(['Triaged', 'Assigned', 'In Review'])]) if len(claims_df) > 0 else 0, 
                                    className="text-info"),
                            html.P("In Progress", className="mb-0")
                        ])
                    ])
                ], width=3),
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H4(
                                f"${float(claims_df['claimed_amount'].sum()):,.2f}" if len(claims_df) > 0 and 'claimed_amount' in claims_df.columns else "$0.00", 
                                className="text-success"
                            ),
                            html.P("Total Amount", className="mb-0")
                        ])
                    ])
                ], width=3)
            ], className="mb-4"),
            
            
            # Visualizations Section
            html.Hr(className="my-4"),
            html.H4("Analytics & Insights", className="mb-3"),
            
            # First row of charts
            dbc.Row([
                dbc.Col([
                    dcc.Graph(figure=create_claims_by_type_chart(claims_df), config={'displayModeBar': False})
                ], width=4),
                dbc.Col([
                    dcc.Graph(figure=create_claims_by_status_chart(claims_df), config={'displayModeBar': False})
                ], width=4),
                dbc.Col([
                    dcc.Graph(figure=create_claims_timeline_chart(claims_df), config={'displayModeBar': False})
                ], width=4)
            ], className="mb-4"),
            
            # Second row of charts
            dbc.Row([
                dbc.Col([
                    dcc.Graph(figure=create_amount_distribution_chart(claims_df), config={'displayModeBar': False})
                ], width=6),
                dbc.Col([
                    dcc.Graph(figure=create_location_heatmap(claims_df), config={'displayModeBar': False})
                ], width=6)
            ], className="mb-4"),
            
            # Third row - Sankey diagram
            dbc.Row([
                dbc.Col([
                    dcc.Graph(figure=create_sankey_diagram(claims_df), config={'displayModeBar': False})
                ], width=12)
            ], className="mb-4"),
            
            html.Hr(className="my-4"),
            
            # Claims table with risk scores and assignment
            dbc.Row([
                dbc.Col([
                    html.H4("All Claims", className="mb-3"),
                    html.Div([
                        dbc.Table([
                            html.Thead([
                                html.Tr([
                                    html.Th("Claim #"),
                                    html.Th("Policyholder"),
                                    html.Th("Type"),
                                    html.Th("Date Reported"),
                                    html.Th("Amount"),
                                    html.Th("Status"),
                                    html.Th("Risk Score"),
                                    html.Th("Assigned To")
                                ])
                            ]),
                            html.Tbody([
                                html.Tr([
                                    html.Td(row['claim_number']),
                                    html.Td(row['policyholder_name']),
                                    html.Td(row['claim_type']),
                                    html.Td(str(row['date_reported'])),
                                    html.Td(f"${float(row['claimed_amount']):,.2f}"),
                                    html.Td([
                                        html.Span(row['claim_status'], className=f"badge bg-{'warning' if row['claim_status'] == 'New' else 'info' if row['claim_status'] in ['Triaged', 'Assigned'] else 'danger' if row['claim_status'] == 'Escalated' else 'success'}")
                                    ]),
                                    html.Td([
                                        html.Span(
                                            str(calculate_risk_score(row['claim_type'], float(row['claimed_amount']), row['claim_status'])),
                                            className=f"badge bg-{'danger' if calculate_risk_score(row['claim_type'], float(row['claimed_amount']), row['claim_status']) >= 8 else 'warning' if calculate_risk_score(row['claim_type'], float(row['claimed_amount']), row['claim_status']) >= 6 else 'success'}",
                                            style={'fontSize': '14px', 'padding': '6px 12px'}
                                        )
                                    ]),
                                    html.Td(
                                        row['assigned_adjuster'] if row['claim_status'] == 'Assigned' and pd.notna(row.get('assigned_adjuster')) 
                                        else dbc.Button("Assign", id={'type': 'assign-claim-btn', 'index': row['claim_id']}, 
                                                       color="primary", size="sm", className="me-1")
                                    )
                                ]) for idx, row in claims_df.iterrows()
                            ]) if len(claims_df) > 0 else html.Tbody([html.Tr([html.Td("No claims to review.", colSpan=8, className="text-muted")])])
                        ], striped=True, bordered=True, hover=True, responsive=True, size='sm')
                    ]) if len(claims_df) > 0 else html.P("No claims to review.", className="text-muted")
                ])
            ]),
            
            # Assignment modal
            dbc.Modal([
                dbc.ModalHeader(dbc.ModalTitle("Assign Claim")),
                dbc.ModalBody([
                    html.P(id="assign-claim-info", className="mb-3"),
                    dbc.Label("Select Adjuster"),
                    dcc.Dropdown(
                        id="assign-adjuster-dropdown",
                        placeholder="Choose an adjuster...",
                        className="mb-3"
                    ),
                    html.Div(id="assign-feedback", className="text-danger mb-3")
                ]),
                dbc.ModalFooter([
                    dbc.Button("Cancel", id="close-assign-modal", color="secondary", className="me-2"),
                    dbc.Button("Assign Claim", id="confirm-assign-button", color="primary")
                ])
            ], id="assign-modal", size="lg", is_open=False),
            
            dcc.Store(id='selected-claim-id', storage_type='memory')
        ], fluid=True)
    ])

# App layout with session store and navigation trigger
dash_app.layout = html.Div([
    dcc.Store(id='session-store', storage_type='session'),
    dcc.Store(id='logout-trigger', storage_type='memory', data=0),
    dcc.Store(id='refresh-trigger', storage_type='memory', data=0),
    dcc.Location(id='url', refresh=False),
    html.Div(id='page-content', children=create_login_page())
])

# Main navigation callback - only references components that always exist
@dash_app.callback(
    Output('page-content', 'children'),
    [Input('url', 'pathname'),
     Input('session-store', 'data'),
     Input('logout-trigger', 'data'),
     Input('refresh-trigger', 'data')],
    prevent_initial_call=False
)
def handle_navigation(pathname, session_data, logout_trigger, refresh_trigger):
    print(f"Navigation callback: session_data={bool(session_data)}, refresh={refresh_trigger}")
    
    # Check if user has an active session
    if session_data and session_data.get('user_type'):
        try:
            if session_data['user_type'] == 'policyholder' and 'policyholder_id' in session_data:
                claims_df = get_claims_for_policyholder(session_data['policyholder_id'])
                print(f"Loading policyholder dashboard for {session_data.get('first_name')} with {len(claims_df)} claims")
                return create_dashboard(session_data, claims_df)
            elif session_data['user_type'] == 'adjuster' and 'adjuster_id' in session_data:
                claims_df = get_all_claims()
                print(f"Loading adjuster dashboard for {session_data.get('adjuster_name')} with {len(claims_df)} claims")
                return create_adjuster_dashboard(session_data, claims_df)
        except Exception as e:
            print(f"Session restore error: {e}")
            import traceback
            traceback.print_exc()
            return create_login_page()
    
    # Default: show login page
    print("No valid session, showing login page")
    return create_login_page()

# Policyholder login callback
@dash_app.callback(
    [Output('session-store', 'data', allow_duplicate=True),
     Output('policyholder-login-error', 'children')],
    [Input('policyholder-login-button', 'n_clicks')],
    [State('policyholder-email', 'value'),
     State('session-store', 'data')],
    prevent_initial_call=True
)
def handle_policyholder_login(n_clicks, email, current_session):
    if not n_clicks:
        return current_session, ""
    
    if not email:
        return current_session, "Please enter your email address"
    
    try:
        print(f"Attempting policyholder login for: {email}")
        policyholder_info = get_policyholder_by_email(email)
        if policyholder_info:
            print(f"Policyholder login successful: {policyholder_info['first_name']} {policyholder_info['last_name']}")
            return policyholder_info, ""
        else:
            print("Policyholder not found")
            return current_session, "Email not found. Please check your email address."
    except Exception as e:
        print(f"Policyholder login error: {e}")
        import traceback
        traceback.print_exc()
        return current_session, f"Error: {str(e)}"

# Adjuster login callback
@dash_app.callback(
    [Output('session-store', 'data', allow_duplicate=True),
     Output('adjuster-login-error', 'children')],
    [Input('adjuster-login-button', 'n_clicks')],
    [State('adjuster-email', 'value'),
     State('session-store', 'data')],
    prevent_initial_call=True
)
def handle_adjuster_login(n_clicks, email, current_session):
    if not n_clicks:
        return current_session, ""
    
    if not email:
        return current_session, "Please enter your email address"
    
    try:
        print(f"Attempting adjuster login for: {email}")
        adjuster_info = get_adjuster_by_email(email)
        if adjuster_info:
            print(f"Adjuster login successful: {adjuster_info['adjuster_name']}")
            return adjuster_info, ""
        else:
            print("Adjuster not found")
            return current_session, "Email not found. Please use format: firstname.lastname@insurer.com"
    except Exception as e:
        print(f"Adjuster login error: {e}")
        import traceback
        traceback.print_exc()
        return current_session, f"Error: {str(e)}"

# Logout callback - only fires when logout button exists
@dash_app.callback(
    [Output('session-store', 'data', allow_duplicate=True),
     Output('logout-trigger', 'data')],
    [Input('logout-button', 'n_clicks')],
    [State('logout-trigger', 'data'),
     State('session-store', 'data')],
    prevent_initial_call=True
)
def handle_logout(n_clicks, current_trigger, current_session):
    print(f"Logout callback: n_clicks={n_clicks}")
    if n_clicks and n_clicks > 0:
        print("Logging out user")
        return {}, current_trigger + 1
    # Don't clear session if button wasn't actually clicked
    return current_session, current_trigger

# Claim modal callback - only fires when dashboard is shown
@dash_app.callback(
    Output('claim-modal', 'is_open'),
    [Input('open-claim-modal', 'n_clicks'),
     Input('close-claim-modal', 'n_clicks')],
    [State('claim-modal', 'is_open')],
    prevent_initial_call=True
)
def toggle_claim_modal(open_clicks, close_clicks, is_open):
    ctx = callback_context
    if ctx.triggered:
        button_id = ctx.triggered[0]['prop_id'].split('.')[0]
        if button_id in ['open-claim-modal', 'close-claim-modal']:
            return not is_open
    return is_open

# Claim submission callback
@dash_app.callback(
    [Output('claim-submit-feedback', 'children'),
     Output('url', 'pathname', allow_duplicate=True),
     Output('claim-modal', 'is_open', allow_duplicate=True)],
    [Input('submit-claim-button', 'n_clicks')],
    [State('session-store', 'data'),
     State('new-claim-policy-id', 'value'),
     State('new-claim-type', 'value'),
     State('new-claim-date-loss', 'value'),
     State('new-claim-amount', 'value'),
     State('new-claim-description', 'value'),
     State('claim-modal', 'is_open')],
    prevent_initial_call=True
)
def submit_new_claim(n_clicks, session_data, policy_id, claim_type, date_loss, amount, description, modal_is_open):
    print(f"\n=== SUBMIT CALLBACK ===")
    print(f"n_clicks: {n_clicks}")
    print(f"session_data: {session_data}")
    print(f"Inputs - policy_id: {policy_id}, type: {claim_type}, amount: {amount}, date: {date_loss}")
    
    if not n_clicks:
        return "", "/", modal_is_open
    
    if not session_data or 'policyholder_id' not in session_data:
        print("ERROR: No valid session data!")
        return "Session expired. Please refresh the page and log in again.", "/", modal_is_open
    
    # Validate inputs
    if not all([policy_id, claim_type, date_loss, amount, description]):
        print(f"Validation failed.")
        return "Please fill in all fields", "/", modal_is_open
    
    try:
        print(f"Calling insert_new_claim for policyholder {session_data['policyholder_id']}")
        # Insert claim
        claim_number = insert_new_claim(
            session_data['policyholder_id'],
            policy_id,
            claim_type,
            amount,
            description,
            date_loss
        )
        print(f"SUCCESS! Claim {claim_number} created. Reloading page.")
        # Trigger page reload by changing pathname (navigation callback will reload dashboard)
        return html.Span(f"Claim {claim_number} submitted! Reloading...", className="text-success"), "/dashboard", False
    except Exception as e:
        print(f"ERROR in submit callback: {e}")
        import traceback
        traceback.print_exc()
        return f"Error submitting claim: {str(e)}", "/", modal_is_open


# Assignment modal callbacks
@dash_app.callback(
    [Output('assign-modal', 'is_open'),
     Output('assign-claim-info', 'children'),
     Output('assign-adjuster-dropdown', 'options'),
     Output('selected-claim-id', 'data')],
    [Input({'type': 'assign-claim-btn', 'index': ALL}, 'n_clicks'),
     Input('close-assign-modal', 'n_clicks')],
    [State('assign-modal', 'is_open'),
     State('selected-claim-id', 'data')],
    prevent_initial_call=True
)
def toggle_assign_modal(assign_clicks, close_click, is_open, current_claim_id):
    """Open assignment modal when Assign button is clicked"""
    ctx = callback_context
    
    if not ctx.triggered:
        return is_open, "", [], current_claim_id
    
    trigger_id = ctx.triggered[0]['prop_id']
    print(f"Assignment callback triggered: {trigger_id}")
    
    # Check if close button was clicked
    if 'close-assign-modal' in trigger_id:
        print("Closing assignment modal")
        return False, "", [], current_claim_id
    
    # Check if assign button was clicked
    if 'assign-claim-btn' in trigger_id:
        # Extract the claim_id from the triggered button
        import json
        button_data = json.loads(trigger_id.split('.')[0])
        claim_id = button_data['index']
        
        print(f"Opening assignment modal for claim: {claim_id}")
        
        # Get claim info
        query = f"""
            SELECT c.claim_number, c.claim_type, c.claimed_amount, 
                   CONCAT(p.first_name, ' ', p.last_name) as policyholder_name
            FROM shreya_mishra.cta.incoming_claim c
            LEFT JOIN shreya_mishra.cta.policyholder p ON c.policyholder_id = p.policyholder_id
            WHERE c.claim_id = '{claim_id}'
        """
        claim_df = execute_query(query)
        
        # Get list of active adjusters
        adjuster_query = """
            SELECT adjuster_id, adjuster_name, skill_level, department
            FROM shreya_mishra.cta.adjuster
            WHERE active_status = true
            ORDER BY adjuster_name
        """
        adjusters_df = execute_query(adjuster_query)
        
        if not claim_df.empty and not adjusters_df.empty:
            claim_info = f"Claim: {claim_df.iloc[0]['claim_number']} | Type: {claim_df.iloc[0]['claim_type']} | Amount: ${float(claim_df.iloc[0]['claimed_amount']):,.2f} | Policyholder: {claim_df.iloc[0]['policyholder_name']}"
            adjuster_options = [
                {'label': f"{row['adjuster_name']} ({row['skill_level']}, {row['department']})", 
                 'value': row['adjuster_id']}
                for _, row in adjusters_df.iterrows()
            ]
            print(f"Found {len(adjuster_options)} adjusters")
            return True, claim_info, adjuster_options, claim_id
        else:
            print(f"Could not load claim or adjusters data")
            return False, "", [], current_claim_id
    
    # Default
    return is_open, "", [], current_claim_id

@dash_app.callback(
    [Output('assign-feedback', 'children'),
     Output('assign-modal', 'is_open', allow_duplicate=True),
     Output('refresh-trigger', 'data', allow_duplicate=True)],
    [Input('confirm-assign-button', 'n_clicks')],
    [State('selected-claim-id', 'data'),
     State('assign-adjuster-dropdown', 'value'),
     State('assign-modal', 'is_open'),
     State('refresh-trigger', 'data')],
    prevent_initial_call=True
)
def confirm_assignment(n_clicks, claim_id, adjuster_id, is_open, current_refresh):
    """Assign claim to selected adjuster"""
    if not n_clicks or not claim_id or not adjuster_id:
        return "", is_open, current_refresh
    
    try:
        print(f"Assigning claim {claim_id} to adjuster {adjuster_id}")
        # Update claim assignment in database
        update_query = f"""
            UPDATE shreya_mishra.cta.incoming_claim
            SET claim_status = 'Assigned',
                assigned_adjuster_id = '{adjuster_id}'
            WHERE claim_id = '{claim_id}'
        """
        execute_query(update_query)
        
        print(f"Successfully assigned claim {claim_id} to adjuster {adjuster_id}")
        # Close modal and trigger refresh
        return html.Span("Claim assigned successfully!", className="text-success"), False, current_refresh + 1
    except Exception as e:
        print(f"Error assigning claim: {e}")
        import traceback
        traceback.print_exc()
        return f"Error: {str(e)}", is_open, current_refresh


if __name__ == '__main__':
    dash_app.run(debug=True)
