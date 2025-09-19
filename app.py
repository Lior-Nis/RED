import dash
import dash_bootstrap_components as dbc
from dash import dcc, html, Input, Output, State
import pandas as pd

# Initialize the Dash app
app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        # Bootstrap Icons for <i class="bi ...">
        "https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.css",
    ],
    external_scripts=[],
)
server = app.server

def ils(v):
    """Uniform ILS currency formatting"""
    try:
        return f"₪{float(v):,.0f}"
    except Exception:
        return "₪0"

def max_ltv_for(buyer_status: str) -> float:
    """Bank of Israel style LTV caps"""
    # Practical caps (policy varies; adjust as needed):
    # first-timer ≈ 75%, investor ≈ 50%, upgrader/other ≈ 70%
    caps = {"first-timer": 75.0, "investor": 50.0}
    return caps.get(buyer_status, 70.0)

def calculate_irr(cash_flows, max_iterations=100, tolerance=1e-6):
    """Calculate Internal Rate of Return using Newton-Raphson method"""
    if not cash_flows or len(cash_flows) < 2:
        return 0.0
    
    # Initial guess
    rate = 0.1
    
    for _ in range(max_iterations):
        # Calculate NPV and its derivative
        npv = sum(cf / (1 + rate) ** i for i, cf in enumerate(cash_flows))
        d_npv = sum(-i * cf / (1 + rate) ** (i + 1) for i, cf in enumerate(cash_flows) if i > 0)
        
        if abs(d_npv) < tolerance:
            break
            
        # Newton-Raphson update
        new_rate = rate - npv / d_npv
        
        if abs(new_rate - rate) < tolerance:
            break
            
        rate = new_rate
    
    return rate * 100  # Convert to percentage

def calculate_npv(cash_flows, discount_rate):
    """Calculate Net Present Value"""
    return sum(cf / (1 + discount_rate) ** i for i, cf in enumerate(cash_flows))

def calculate_break_even_months(initial_investment, monthly_cash_flow):
    """Calculate break-even point in months"""
    if monthly_cash_flow <= 0:
        return float('inf')
    return initial_investment / monthly_cash_flow

def apply_scenario_adjustments(base_values, scenario):
    """Apply scenario-based adjustments to input values"""
    if scenario == "conservative":
        return {
            'appreciation_rate': base_values['appreciation_rate'] * 0.7,
            'rent_growth_rate': base_values['rent_growth_rate'] * 0.5,
            'vacancy_rate': base_values['vacancy_rate'] * 1.5,
            'expense_inflation': base_values['expense_inflation'] * 1.2,
        }
    elif scenario == "aggressive":
        return {
            'appreciation_rate': base_values['appreciation_rate'] * 1.4,
            'rent_growth_rate': base_values['rent_growth_rate'] * 1.5,
            'vacancy_rate': base_values['vacancy_rate'] * 0.7,
            'expense_inflation': base_values['expense_inflation'] * 0.8,
        }
    else:  # base case
        return base_values

def create_info_card(title, children):
    """Helper function to create a compact styled card for inputs."""
    return dbc.Card(
        dbc.CardBody([
            html.H6(title, className="fw-bold mb-2 text-primary border-bottom pb-1"),
            html.Div(children)
        ], className="p-2"),
        className="h-100 mb-2"
    )

def create_compact_input(label, input_component):
    """Create a compact input with label"""
    return html.Div([
        html.Label(label, className="form-label small fw-medium mb-1"),
        input_component
    ], className="mb-2")

def create_slider_input(label, id_slider, id_value, min_val, max_val, step, value, unit):
    """Helper function for creating a compact slider with a value display."""
    return html.Div([
        html.Div([
            html.Label(f"{label}", htmlFor=id_slider, className="small fw-medium"),
            html.Span(f"{value}{unit}", id=id_value, className="small fw-bold text-primary")
        ], className="d-flex justify-content-between align-items-center mb-1"),
        dcc.Slider(id=id_slider, min=min_val, max=max_val, step=step, value=value, marks=None, 
                  tooltip={"placement": "bottom", "always_visible": False})
    ], className="mb-2")

# --- App Layout ---
app.layout = dbc.Container([
    # Header
    html.Header([
        html.H2("Real Estate Financial Calculator", className="mb-1 fw-bold"),
        html.P("Model your property's expenses and returns", className="text-muted small mb-2")
    ], className="text-center mb-3"),
    

    # Compact Input Dashboard
    dbc.Row([
        # Basic Property Info
        dbc.Col(create_info_card("Property & Loan", [
            create_compact_input("Buyer Type", dbc.RadioItems(
                id="buyer-status-radio",
                options=[{"label": "Investor", "value": "investor"}, {"label": "First-Timer", "value": "first-timer"}],
                value="first-timer", inline=True, className="small"
            )),
            create_compact_input("Purchase Price", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="purchase-price-input", type="number", value=810000, className="form-control form-control-sm")
            ], size="sm")),
            create_compact_input("Appraised Value", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="appraised-value-input", type="number", value=800000, className="form-control form-control-sm")
            ], size="sm")),
            create_slider_input("LTV", "ltv-slider", "ltv-value", 0, 90, 1, 75, "%"),
            create_slider_input("Interest Rate", "interest-rate-slider", "interest-rate-value", 1, 10, 0.1, 4.5, "%"),
            create_slider_input("Loan Term", "loan-term-slider", "loan-term-value", 5, 30, 1, 30, "y"),
        ]), lg=2),
        
        # Income & Core Expenses
        dbc.Col(create_info_card("Income & Expenses", [
            create_compact_input("Monthly Rent", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="monthly-rent-input", type="number", value=2500, className="form-control form-control-sm")
            ], size="sm")),
            create_compact_input("Arnona (paid during vacancy)", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="property-taxes-input", type="number", value=300, className="form-control form-control-sm")
            ], size="sm")),
            create_compact_input("Maintenance %", dbc.InputGroup([
                dcc.Input(id="maintenance-input", type="number", value=2.5, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Vacancy %", dbc.InputGroup([
                dcc.Input(id="vacancy-percent-input", type="number", value=2, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
        ]), lg=2),

        # Closing Costs
        dbc.Col(create_info_card("Closing Costs", [
            create_compact_input("Lawyer Fee %", dbc.InputGroup([
                dcc.Input(id="lawyer-fee-input", type="number", value=1, step=0.1, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Agent Fee %", dbc.InputGroup([
                dcc.Input(id="agent-fee-input", type="number", value=1.7, step=0.1, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Mortgage Fee %", dbc.InputGroup([
                dcc.Input(id="mortgage-dealer-fee-input", type="number", value=1, step=0.1, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Other Closing Costs", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="other-closing-costs-input", type="number", value=0, className="form-control form-control-sm")
            ], size="sm")),
            create_compact_input("Monthly Other Expenses", dbc.InputGroup([
                dbc.InputGroupText("₪", className="small"), 
                dcc.Input(id="other-expenses-input", type="number", value=50, className="form-control form-control-sm")
            ], size="sm")),
        ]), lg=2),
        
        # Advanced Analysis
        dbc.Col(create_info_card("Time Analysis", [
            create_compact_input("Period", dcc.Dropdown(
                id="analysis-period-dropdown",
                options=[{"label": f"{i}Y", "value": i} for i in [5, 10, 15, 20]],
                value=10, clearable=False, className="small"
            )),
            create_slider_input("Appreciation", "appreciation-slider", "appreciation-value", 0, 8, 0.1, 4, "%"),
            create_slider_input("Rent Growth", "rent-growth-slider", "rent-growth-value", 0, 6, 0.1, 3, "%"),
            create_slider_input("Expense Inflation", "expense-inflation-slider", "expense-inflation-value", 0, 6, 0.1, 2, "%"),
        ]), lg=2),
        
        # Tax Settings
        dbc.Col(create_info_card("Tax Settings", [
            html.Div([
                create_compact_input("Rental Tax", dcc.Dropdown(
                    id="rental-tax-mode",
                    options=[
                        {"label": "10% Gross", "value": "ten_percent_gross"},
                        {"label": "Progressive", "value": "progressive"},
                        {"label": "Tax-Free", "value": "tax_free"}
                    ],
                    value="tax_free", clearable=False, className="small"
                )),
                # html.Small("Most use 10% gross for simplicity", className="text-muted", style={'fontSize': '10px'})
            ]),
            create_compact_input("Income Tax %", dbc.InputGroup([
                dcc.Input(id="tax-bracket-input", type="number", value=0, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Reserve Fund %", dbc.InputGroup([
                dcc.Input(id="reserve-fund-input", type="number", value=5, className="form-control form-control-sm"), 
                dbc.InputGroupText("% rent", className="small")
            ], size="sm")),
        ]), lg=2),
        
        # Controls & Exit
        dbc.Col(create_info_card("Analysis & Exit", [
            create_compact_input("Scenario", dcc.Dropdown(
                id="scenario-dropdown",
                options=[{"label": "Base", "value": "base"}, {"label": "Conservative", "value": "conservative"}, {"label": "Aggressive", "value": "aggressive"}],
                value="base", clearable=False, className="small"
            )),
            create_compact_input("Selling Costs %", dbc.InputGroup([
                dcc.Input(id="selling-costs-input", type="number", value=30, step=0.1, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            create_compact_input("Exit Cap Rate %", dbc.InputGroup([
                dcc.Input(id="exit-cap-rate-input", type="number", value=0, step=0.1, className="form-control form-control-sm"), 
                dbc.InputGroupText("%", className="small")
            ], size="sm")),
            html.Div([
                dbc.Button("Generate Report", id="generate-report-btn", color="primary", size="sm", className="w-100 mb-2"),
                html.Small("Includes all metrics, projections & scenarios", className="text-muted d-block text-center", style={'fontSize': '10px'})
            ], className="mt-2"),
        ]), lg=2),
    ], className="g-2 mb-3"),

    # Comprehensive Report Section
    html.Div(id="report-container", children=[
        html.Div([
             html.Div([
                html.I(className="bi bi-graph-up-arrow fs-4 text-secondary mb-2"),
                html.H6("Fill in the details above and click 'Generate Report'", className="text-muted")
            ], className="text-center p-3 border rounded bg-light")
        ], id="placeholder-div"),
        
        html.Div([
            # All Cards in One Row
            dbc.Row([
                # Investment Summary & Key Metrics
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.H6("Investment Summary & Key Metrics", className="mb-0 fw-bold text-dark")
                        ], className="py-2 bg-light"),
                        dbc.CardBody([
                            # Summary Metrics
                            html.Div([
                                html.H6("Summary", className="text-primary fw-bold mb-2 pb-1 border-bottom border-primary"),
                                html.Div([
                                    html.Span("Monthly Cash Flow", className="small"),
                                    html.Span(id="total-cash-flow-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Total Investment", className="small"),
                                    html.Span(id="total-investment-output", className="fw-bold small text-secondary")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Cash-on-Cash Return", className="small"),
                                    html.Span(id="coc-return-output", className="fw-bold small text-info")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("10-Year IRR", className="small"),
                                    html.Span(id="irr-output", className="fw-bold small text-success")
                                ], className="d-flex justify-content-between mb-2"),
                            ], className="mb-3"),

                            # Key Metrics
                            html.Div([
                                html.H6("Key Metrics", className="text-info fw-bold mb-2 pb-1 border-bottom border-info"),
                                html.Div([
                                    html.Span("Cap Rate", className="small"),
                                    html.Span(id="cap-rate-output", className="fw-bold small text-info")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Net Present Value", className="small"),
                                    html.Span(id="npv-output", className="fw-bold small text-success")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Break-Even", className="small"),
                                    html.Span(id="breakeven-output", className="fw-bold small text-warning")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Monthly Tax", className="small"),
                                    html.Span(id="rental-tax-output", className="fw-bold small text-secondary")
                                ], className="d-flex justify-content-between")
                            ])
                        ], className="p-2", style={'min-height': '300px'})
                    ], className="shadow-sm h-100")
                ], width=3),

                # Monthly Analysis
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.H6("Monthly Analysis", className="mb-0 fw-bold text-dark")
                        ], className="py-2 bg-light"),
                        dbc.CardBody([
                            # Income
                            html.Div([
                                html.H6("Income", className="text-success fw-bold mb-2 pb-1 border-bottom border-success"),
                                html.Div([
                                    html.Span("Monthly Rent", className="small"),
                                    html.Span(id="monthly-rent-display", className="fw-bold small text-success")
                                ], className="d-flex justify-content-between mb-2"),
                            ], className="mb-3"),

                            # Major Expenses
                            html.Div([
                                html.H6("Major Expenses", className="text-danger fw-bold mb-2 pb-1 border-bottom border-danger"),
                                html.Div([
                                    html.Span("Mortgage Payment", className="small"),
                                    html.Span(id="monthly-mortgage-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Maintenance & Repairs", className="small"),
                                    html.Span(id="maintenance-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Vacancy Loss", className="small"),
                                    html.Span(id="vacancy-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Other Expenses", className="small"),
                                    html.Span(id="other-expenses-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-2"),
                                html.Div([
                                    html.Strong("Total Monthly Expenses", className="small"),
                                    html.Strong(id="total-monthly-expenses-output", className="text-danger small")
                                ], className="d-flex justify-content-between p-2 bg-danger bg-opacity-10 rounded border border-danger"),
                            ])
                        ], className="p-2", style={'min-height': '300px'})
                    ], className="shadow-sm h-100")
                ], width=3),

                # Investment Breakdown
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.H6("Investment Breakdown", className="mb-0 fw-bold text-dark")
                        ], className="py-2 bg-light"),
                        dbc.CardBody([
                            # Purchase
                            html.Div([
                                html.H6("Purchase", className="text-primary fw-bold mb-2 pb-1 border-bottom border-primary"),
                                html.Div([
                                    html.Span("Property Price", className="small"),
                                    html.Span(id="purchase-total-output", className="fw-bold small text-primary")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Down Payment", className="small"),
                                    html.Span(id="equity-amount-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-2"),
                            ], className="mb-3"),

                            # Closing Costs
                            html.Div([
                                html.H6("Closing Costs", className="text-warning fw-bold mb-2 pb-1 border-bottom border-warning"),
                                html.Div([
                                    html.Span("Purchase Tax", className="small"),
                                    html.Span(id="purchase-tax-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-1"),
                                html.Div([
                                    html.Span("Legal & Agent Fees", className="small"),
                                    html.Span(id="lawyer-fee-output", className="fw-bold small")
                                ], className="d-flex justify-content-between mb-2"),
                                html.Div([
                                    html.Strong("Total Closing Costs", className="small"),
                                    html.Strong(id="total-closing-costs-output", className="text-warning small")
                                ], className="d-flex justify-content-between p-2 bg-warning bg-opacity-10 rounded border border-warning"),
                            ])
                        ], className="p-2", style={'min-height': '300px'})
                    ], className="shadow-sm h-100")
                ], width=3),

                # Multi-Year Projections
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.H6("Multi-Year Projections", className="mb-0 fw-bold text-dark")
                        ], className="py-2 bg-light"),
                        dbc.CardBody([
                            html.Div(id="projections-table", className="", style={'max-height': '270px', 'overflow-y': 'auto', 'font-size': '12px'})
                        ], className="p-2", style={'min-height': '300px'})
                    ], className="shadow-sm h-100")
                ], width=3),
            ], className="mb-2 g-0 w-100"),

        ], id="report-content-div", style={'display': 'none'})
    ])
], fluid=True, className="px-0")


# --- Callbacks ---

# Update slider value displays
@app.callback(Output("ltv-value", "children"), Input("ltv-slider", "value"))
def update_ltv_display(value): return f"{value}%"

@app.callback(Output("interest-rate-value", "children"), Input("interest-rate-slider", "value"))
def update_interest_rate_display(value): return f"{value}%"

@app.callback(Output("loan-term-value", "children"), Input("loan-term-slider", "value"))
def update_loan_term_display(value): return f"{value} years"

@app.callback(Output("appreciation-value", "children"), Input("appreciation-slider", "value"))
def update_appreciation_display(value): return f"{value}% annually"

@app.callback(Output("rent-growth-value", "children"), Input("rent-growth-slider", "value"))
def update_rent_growth_display(value): return f"{value}% annually"

@app.callback(Output("expense-inflation-value", "children"), Input("expense-inflation-slider", "value"))
def update_expense_inflation_display(value): return f"{value}% annually"




# Main calculation callback
@app.callback(
    Output("placeholder-div", "style"),
    Output("report-content-div", "style"),
    # Summary Outputs
    Output("total-cash-flow-output", "children"),
    Output("total-cash-flow-output", "className"),
    Output("total-investment-output", "children"),
    Output("cap-rate-output", "children"),
    Output("coc-return-output", "children"),
    Output("irr-output", "children"),
    # Monthly Analysis Outputs
    Output("monthly-rent-display", "children"),
    Output("monthly-mortgage-output", "children"),
    Output("maintenance-output", "children"),
    Output("vacancy-output", "children"),
    Output("other-expenses-output", "children"),
    Output("total-monthly-expenses-output", "children"),
    # Investment Breakdown Outputs
    Output("purchase-total-output", "children"),
    Output("equity-amount-output", "children"),
    Output("purchase-tax-output", "children"),
    Output("lawyer-fee-output", "children"),
    Output("total-closing-costs-output", "children"),
    # Key Metrics Outputs
    Output("npv-output", "children"),
    Output("breakeven-output", "children"),
    Output("rental-tax-output", "children"),
    # Projections
    Output("projections-table", "children"),
    Input("generate-report-btn", "n_clicks"),
    # States for all inputs
    State("buyer-status-radio", "value"),
    State("purchase-price-input", "value"),
    State("appraised-value-input", "value"),
    State("ltv-slider", "value"),
    State("interest-rate-slider", "value"),
    State("loan-term-slider", "value"),
    State("monthly-rent-input", "value"),
    State("property-taxes-input", "value"),
    State("maintenance-input", "value"),
    State("other-expenses-input", "value"),
    State("lawyer-fee-input", "value"),
    State("agent-fee-input", "value"),
    State("mortgage-dealer-fee-input", "value"),
    State("other-closing-costs-input", "value"),
    State("vacancy-percent-input", "value"),
    State("rental-tax-mode", "value"),
    # Advanced analysis states
    State("analysis-period-dropdown", "value"),
    State("appreciation-slider", "value"),
    State("rent-growth-slider", "value"),
    State("expense-inflation-slider", "value"),
    State("tax-bracket-input", "value"),
    State("reserve-fund-input", "value"),
    State("selling-costs-input", "value"),
    State("exit-cap-rate-input", "value"),
    State("scenario-dropdown", "value"),
    prevent_initial_call=True
)
def generate_report(n_clicks, buyer_status, purchase_price, appraised_value, ltv, interest_rate, loan_term_years, monthly_rent,
                      property_taxes, maintenance_percent, other_expenses, lawyer_fee_percent, agent_fee_percent,
                      mortgage_dealer_fee_percent, other_closing_costs, vacancy_percent, rental_tax_mode,
                      analysis_period, appreciation_rate, rent_growth_rate, expense_inflation, tax_bracket,
                      reserve_fund_percent, selling_costs_percent, exit_cap_rate, scenario):
    
    # --- Helper Functions ---
    def format_currency(value):
        return f"ILS {round(value):,}"

    def calculate_purchase_tax(price, status):
        price = float(price)
        if price <= 0: return 0
        if status == 'investor':
            return price * 0.08 if price <= 6055070 else (6055070 * 0.08) + ((price - 6055070) * 0.10)
        else: # First-time buyer
            tax = 0
            b1, b2, b3, b4 = 1978745, 2347040, 6055070, 19787450
            if price <= b1: return 0
            if price > b1: tax += (min(price, b2) - b1) * 0.035
            if price > b2: tax += (min(price, b3) - b2) * 0.05
            if price > b3: tax += (min(price, b4) - b3) * 0.08
            if price > b4: tax += (price - b4) * 0.10
            return tax
    
    # --- Input Validation and Conversion ---
    purchase_price = float(purchase_price or 0)
    appraised_value = float(appraised_value or 0)
    ltv = float(ltv or 0) / 100
    interest_rate = float(interest_rate or 0) / 100
    loan_term_years = int(loan_term_years or 0)
    monthly_rent = float(monthly_rent or 0)
    property_taxes = float(property_taxes or 0)
    maintenance_percent = float(maintenance_percent or 0) / 100
    vacancy_percent = float(vacancy_percent or 0.0) / 100.0
    other_expenses = float(other_expenses or 0)
    lawyer_fee_percent = float(lawyer_fee_percent or 0) / 100
    agent_fee_percent = float(agent_fee_percent or 0) / 100
    mortgage_dealer_fee_percent = float(mortgage_dealer_fee_percent or 0) / 100
    other_closing_costs = float(other_closing_costs or 0)
    
    # Apply LTV caps based on buyer status
    max_allowed = max_ltv_for(buyer_status)
    if (ltv * 100.0) > max_allowed:
        ltv = max_allowed / 100.0

    # Convert advanced inputs
    analysis_period = int(analysis_period or 10)
    appreciation_rate = float(appreciation_rate or 0) / 100
    rent_growth_rate = float(rent_growth_rate or 0) / 100
    expense_inflation = float(expense_inflation or 0) / 100
    tax_bracket = float(tax_bracket or 31) / 100  # Direct percentage input
    reserve_fund_percent = float(reserve_fund_percent or 5) / 100
    selling_costs_percent = float(selling_costs_percent or 6) / 100
    exit_cap_rate = float(exit_cap_rate or 5.5) / 100
    
    # Simplified - use standard Israeli values
    capital_gains_tax = 0.25  # Standard 25% in Israel
    discount_rate = 0.08  # Standard 8% discount rate

    # Basic error handling
    if purchase_price <= 0 or monthly_rent < 0:
        # Hide report, show placeholder
        return (
            {'display': 'block'}, {'display': 'none'},
            "", "", "", "", "", "",
            "", "", "", "", "", "",
            "", "", "", "", "",
            "", "", "", ""
        )

    # --- Calculations ---
    mortgage_base = min(purchase_price, appraised_value)
    mortgage_amount = mortgage_base * ltv
    equity_amount = purchase_price - mortgage_amount
    
    purchase_tax_cost = calculate_purchase_tax(purchase_price, buyer_status)
    lawyer_fee_cost = purchase_price * lawyer_fee_percent * 1.17
    agent_fee_cost = purchase_price * agent_fee_percent * 1.17
    mortgage_dealer_fee_cost = mortgage_amount * mortgage_dealer_fee_percent * 1.17
    total_closing_costs = purchase_tax_cost + lawyer_fee_cost + agent_fee_cost + mortgage_dealer_fee_cost + other_closing_costs
    total_investment = equity_amount + total_closing_costs

    monthly_interest_rate = interest_rate / 12
    num_payments = loan_term_years * 12
    monthly_mortgage_payment = 0
    if monthly_interest_rate > 0 and num_payments > 0:
        monthly_mortgage_payment = mortgage_amount * (monthly_interest_rate * (1 + monthly_interest_rate)**num_payments) / ((1 + monthly_interest_rate)**num_payments - 1)
    
    # Vacancy loss (monthly)
    vacancy_loss = monthly_rent * vacancy_percent

    # Arnona typically paid by tenant; owner pays only when vacant:
    effective_property_taxes = property_taxes * vacancy_percent

    maintenance_cost = monthly_rent * maintenance_percent

    # Total monthly expenses (now uses effective_property_taxes and vacancy loss)
    total_monthly_expenses = (
        monthly_mortgage_payment
        + effective_property_taxes
        + maintenance_cost
        + other_expenses
        + vacancy_loss
    )
    
    total_cash_flow = monthly_rent - total_monthly_expenses
    annual_cash_flow = total_cash_flow * 12
    
    annual_gross_rent = monthly_rent * 12
    annual_op_expenses = (
        (effective_property_taxes + maintenance_cost + other_expenses + vacancy_loss) * 12
    )
    noi = annual_gross_rent - annual_op_expenses
    
    cap_rate = (noi / purchase_price) * 100 if purchase_price > 0 else 0
    
    # Compute rental tax (monthly)
    monthly_rental_tax = 0.0
    if rental_tax_mode == "ten_percent_gross":
        monthly_rental_tax = monthly_rent * 0.10
    elif rental_tax_mode == "progressive":
        # Progressive tax with deductions (simplified calculation)
        annual_rent = monthly_rent * 12
        deductible_expenses = (effective_property_taxes + maintenance_cost + other_expenses + vacancy_loss) * 12
        mortgage_interest = monthly_mortgage_payment * 12 * 0.7  # Approximate interest portion
        total_deductions = deductible_expenses + mortgage_interest
        taxable_income = max(0, annual_rent - total_deductions)
        annual_tax = taxable_income * tax_bracket  # Use income tax bracket
        monthly_rental_tax = annual_tax / 12
    elif rental_tax_mode == "tax_free":
        monthly_rental_tax = 0.0
    
    after_tax_cash_flow = (monthly_rent - total_monthly_expenses - monthly_rental_tax)
    after_tax_annual_cash_flow = after_tax_cash_flow * 12
    
    # Cash-on-cash (after-tax)
    coc_return = (after_tax_annual_cash_flow / total_investment * 100.0) if total_investment > 0 else 0.0

    cash_flow_class = "text-success" if after_tax_cash_flow >= 0 else "text-danger"

    # --- Advanced Analysis ---
    # Apply scenario adjustments
    base_values = {
        'appreciation_rate': appreciation_rate,
        'rent_growth_rate': rent_growth_rate,
        'vacancy_rate': vacancy_percent,
        'expense_inflation': expense_inflation,
    }
    adjusted_values = apply_scenario_adjustments(base_values, scenario)
    
    # Multi-year projections
    projections = []
    cash_flows = [-equity_amount]  # Initial investment (negative)
    
    current_rent = monthly_rent
    current_expenses = total_monthly_expenses
    current_property_value = purchase_price
    remaining_loan_balance = mortgage_amount
    
    for year in range(1, analysis_period + 1):
        # Update values for this year
        current_rent *= (1 + adjusted_values['rent_growth_rate'])
        current_expenses *= (1 + adjusted_values['expense_inflation'])
        current_property_value *= (1 + adjusted_values['appreciation_rate'])
        
        # Calculate loan balance (simplified)
        if monthly_mortgage_payment > 0:
            annual_payment = monthly_mortgage_payment * 12
            interest_payment = remaining_loan_balance * interest_rate
            principal_payment = annual_payment - interest_payment
            remaining_loan_balance = max(0, remaining_loan_balance - principal_payment)
        
        # Annual cash flow
        annual_rent = current_rent * 12
        annual_expenses = current_expenses * 12
        
        # Calculate annual rental tax based on regime
        if rental_tax_mode == "ten_percent_gross":
            annual_rental_tax = annual_rent * 0.10
        elif rental_tax_mode == "progressive":
            mortgage_interest = remaining_loan_balance * interest_rate if remaining_loan_balance > 0 else 0
            total_deductions = annual_expenses + mortgage_interest
            taxable_income = max(0, annual_rent - total_deductions)
            annual_rental_tax = taxable_income * tax_bracket
        else:
            annual_rental_tax = 0.0
            
        annual_cash_flow = annual_rent - annual_expenses - annual_rental_tax
        cash_flows.append(annual_cash_flow)
        
        projections.append({
            'Year': year,
            'Rent': ils(annual_rent),
            'Expenses': ils(annual_expenses),
            'Cash Flow': ils(annual_cash_flow),
            'Property Value': ils(current_property_value),
            'Loan Balance': ils(remaining_loan_balance),
        })
    
    # Final sale (add to last year's cash flow)
    sale_proceeds = current_property_value * (1 - selling_costs_percent)
    capital_gains = max(0, current_property_value - purchase_price)
    capital_gains_tax_amount = capital_gains * capital_gains_tax
    net_sale_proceeds = sale_proceeds - remaining_loan_balance - capital_gains_tax_amount
    
    if cash_flows:
        cash_flows[-1] += net_sale_proceeds
    
    # Calculate advanced metrics
    irr = calculate_irr(cash_flows)
    npv = calculate_npv(cash_flows, discount_rate)
    break_even_months = calculate_break_even_months(equity_amount, after_tax_cash_flow)
    
    # Create projections table with smaller font
    projections_table = html.Div([
        dbc.Table.from_dataframe(
            pd.DataFrame(projections),
            striped=True,
            bordered=True,
            hover=True,
            size="sm",
            className="mb-0"
        )
    ], style={'font-size': '11px'}) if projections else html.Div("No projections available", style={'font-size': '11px'})
    
    # Scenario comparison chart
    scenarios = ['Conservative', 'Base Case', 'Aggressive']
    scenario_irrs = []
    for s in ['conservative', 'base', 'aggressive']:
        s_values = apply_scenario_adjustments(base_values, s)
        # Simplified IRR calculation for scenarios
        s_annual_cf = annual_cash_flow * (1.2 if s == 'aggressive' else 0.8 if s == 'conservative' else 1.0)
        s_cash_flows = [-equity_amount] + [s_annual_cf] * analysis_period
        if s_cash_flows:
            s_cash_flows[-1] += net_sale_proceeds * (1.3 if s == 'aggressive' else 0.7 if s == 'conservative' else 1.0)
        scenario_irrs.append(calculate_irr(s_cash_flows))
    
    scenario_chart = {
        'data': [{'x': scenarios, 'y': scenario_irrs, 'type': 'bar', 'name': 'IRR %'}],
        'layout': {'title': 'IRR by Scenario', 'yaxis': {'title': 'IRR (%)'}, 'margin': {'l': 40, 'r': 20, 't': 40, 'b': 40}}
    }

    # --- Chart ---
    chart_data = {
        'Cost Type': ["Purchase Tax", "Lawyer's Fee", "Agent's Fee", "Mortgage Dealer", "Other"],
        'Amount': [purchase_tax_cost, lawyer_fee_cost, agent_fee_cost, mortgage_dealer_fee_cost, other_closing_costs]
    }
    costs_fig = {
        'data': [{'x': chart_data['Cost Type'], 'y': chart_data['Amount'], 'type': 'bar'}],
        'layout': {'margin': {'l': 30, 'r': 10, 't': 10, 'b': 30}, 'paper_bgcolor': 'rgba(0,0,0,0)', 'plot_bgcolor': 'rgba(0,0,0,0)'}
    }

    # Calculate combined legal & agent fees for simplified display
    combined_legal_agent = lawyer_fee_cost + agent_fee_cost + mortgage_dealer_fee_cost

    # --- Return all outputs ---
    return (
        {'display': 'none'}, {'display': 'flex'},
        ils(after_tax_cash_flow), cash_flow_class, ils(total_investment),
        f"{cap_rate:.2f}%", f"{coc_return:.2f}%", f"{irr:.2f}%",
        # Monthly Analysis
        ils(monthly_rent), ils(monthly_mortgage_payment), ils(maintenance_cost),
        ils(vacancy_loss), ils(other_expenses), ils(total_monthly_expenses),
        # Investment Breakdown
        ils(purchase_price), ils(equity_amount), ils(purchase_tax_cost),
        ils(combined_legal_agent), ils(total_closing_costs),
        # Key Metrics
        ils(npv), f"{break_even_months:.1f}m" if break_even_months != float('inf') else "Never",
        ils(monthly_rental_tax),
        # Projections
        projections_table
    )



if __name__ == "__main__":
    import os
    port = int(os.environ.get('PORT', 8050))
    app.run(debug=False, host='0.0.0.0', port=port)
