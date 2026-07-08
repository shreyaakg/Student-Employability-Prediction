import pandas as pd
import numpy as np
import pickle
import os
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, mean_squared_error, r2_score
import warnings
warnings.filterwarnings('ignore')

def generate_realistic_dataset(n_samples=200, random_state=42):
    """
    Generate a realistic student employability dataset with logical relationships.
    
    Parameters:
    - n_samples: Number of samples to generate
    - random_state: Random seed for reproducibility
    
    Returns:
    - DataFrame with realistic student data
    """
    np.random.seed(random_state)
    
    print(f"Generating realistic dataset with {n_samples} samples...")
    
    # Generate academic scores with realistic distributions
    # Higher scores are less common (using beta distribution)
    tenth = np.random.beta(2, 2, n_samples) * 50 + 50      # 50-100 range
    twelfth = np.random.beta(2, 2, n_samples) * 50 + 50    # 50-100 range
    degree = np.random.beta(2, 2, n_samples) * 50 + 50     # 50-100 range
    
    # Add some correlation between academic scores (students tend to be consistent)
    correlation_factor = 0.3
    for i in range(1, n_samples):
        twelfth[i] = twelfth[i] * (1 - correlation_factor) + tenth[i] * correlation_factor
        degree[i] = degree[i] * (1 - correlation_factor) + ((tenth[i] + twelfth[i]) / 2) * correlation_factor
    
    # Ensure bounds
    tenth = np.clip(tenth, 50, 100)
    twelfth = np.clip(twelfth, 50, 100)
    degree = np.clip(degree, 50, 100)
    
    # Generate skill scores (communication and aptitude)
    # These follow normal distribution with some students excelling
    comm_score = np.random.normal(5.5, 2.0, n_samples)  # Mean 5.5, std 2.0
    apt_score = np.random.normal(5.5, 2.0, n_samples)   # Mean 5.5, std 2.0
    
    # Add slight correlation between communication and aptitude
    for i in range(1, n_samples):
        apt_score[i] = apt_score[i] * 0.8 + comm_score[i] * 0.2
    
    # Ensure bounds (0-10)
    comm_score = np.clip(comm_score, 0, 10)
    apt_score = np.clip(apt_score, 0, 10)
    
    # Calculate derived metrics
    avg_marks = (tenth + twelfth + degree) / 3
    skill_score = (comm_score + apt_score) / 2
    
    # Determine placement using logical rules with some randomness
    placement_prob = np.zeros(n_samples)
    
    for i in range(n_samples):
        # Base probability based on academic performance
        if avg_marks[i] >= 80:
            base_prob = 0.9
        elif avg_marks[i] >= 70:
            base_prob = 0.7
        elif avg_marks[i] >= 65:
            base_prob = 0.5
        elif avg_marks[i] >= 60:
            base_prob = 0.3
        else:
            base_prob = 0.1
        
        # Adjust based on skill scores
        if skill_score[i] >= 8:
            skill_bonus = 0.2
        elif skill_score[i] >= 6:
            skill_bonus = 0.1
        elif skill_score[i] >= 4:
            skill_bonus = 0.0
        else:
            skill_bonus = -0.2
        
        # Combined probability
        placement_prob[i] = np.clip(base_prob + skill_bonus, 0.05, 0.95)
    
    # Generate placement decisions
    placement = np.random.binomial(1, placement_prob, n_samples)
    
    # Add some randomness (flip 5-8% of decisions to simulate real-world unpredictability)
    flip_indices = np.random.choice(n_samples, size=int(n_samples * 0.06), replace=False)
    placement[flip_indices] = 1 - placement[flip_indices]
    
    # Generate salary for placed students
    salary = np.zeros(n_samples)
    
    for i in range(n_samples):
        if placement[i] == 1:
            # Base salary calculation with realistic factors
            base_salary = 3.0  # Minimum starting salary
            
            # Academic performance factor
            academic_factor = (avg_marks[i] - 65) * 0.15 if avg_marks[i] > 65 else 0
            
            # Skill performance factor
            skill_factor = skill_score[i] * 0.3
            
            # Random market factors (±20%)
            market_factor = np.random.normal(0, 0.5)
            
            # Calculate final salary
            calculated_salary = base_salary + academic_factor + skill_factor + market_factor
            
            # Ensure realistic bounds (3-12 LPA)
            salary[i] = np.clip(calculated_salary, 3.0, 12.0)
        else:
            salary[i] = 0.0
    
    # Create DataFrame
    dataset = pd.DataFrame({
        'tenth': np.round(tenth, 2),
        'twelfth': np.round(twelfth, 2),
        'degree': np.round(degree, 2),
        'comm_score': np.round(comm_score, 2),
        'apt_score': np.round(apt_score, 2),
        'placement': placement.astype(int),
        'salary': np.round(salary, 2)
    })
    
    print(f"Dataset generated successfully!")
    print(f"Dataset Statistics:")
    print(f"   • Total samples: {len(dataset)}")
    print(f"   • Placed students: {dataset['placement'].sum()} ({dataset['placement'].mean()*100:.1f}%)")
    print(f"   • Average academic score: {dataset[['tenth', 'twelfth', 'degree']].mean().mean():.1f}")
    print(f"   • Average skill score: {dataset[['comm_score', 'apt_score']].mean().mean():.1f}")
    print(f"   • Average salary (placed): {dataset[dataset['placement']==1]['salary'].mean():.1f} LPA")
    
    return dataset

def save_dataset(dataset, filepath):
    """Save dataset to CSV file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    dataset.to_csv(filepath, index=False)
    print(f"Dataset saved to: {filepath}")

def load_and_preprocess_data(filepath):
    """
    Load and preprocess the dataset.
    
    Parameters:
    - filepath: Path to the CSV dataset
    
    Returns:
    - X: Feature matrix
    - y_placement: Placement target
    - y_salary: Salary target
    """
    print(f"Loading dataset from: {filepath}")
    
    # Check if file exists
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Dataset file not found: {filepath}")
    
    # Load dataset
    df = pd.read_csv(filepath)
    
    # Validate dataset
    if df.empty:
        raise ValueError("Dataset is empty!")
    
    required_columns = ['tenth', 'twelfth', 'degree', 'comm_score', 'apt_score', 'placement', 'salary']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")
    
    print(f"Dataset loaded successfully!")
    print(f"   • Shape: {df.shape}")
    print(f"   • Missing values: {df.isnull().sum().sum()}")
    
    # Drop missing values
    df_clean = df.dropna()
    if len(df_clean) < len(df):
        print(f"Dropped {len(df) - len(df_clean)} rows with missing values")
    
    # Ensure numeric types
    numeric_columns = ['tenth', 'twelfth', 'degree', 'comm_score', 'apt_score', 'placement', 'salary']
    for col in numeric_columns:
        df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
    
    # Drop any rows that couldn't be converted to numeric
    df_clean = df_clean.dropna()
    
    # Prepare features and targets
    X = df_clean[['tenth', 'twelfth', 'degree', 'comm_score', 'apt_score']]
    y_placement = df_clean['placement']
    y_salary = df_clean['salary']
    
    print(f"Preprocessing completed:")
    print(f"   • Final dataset shape: {X.shape}")
    print(f"   • Placement distribution: {y_placement.value_counts().to_dict()}")
    
    return X, y_placement, y_salary

def train_placement_model(X, y_placement):
    """
    Train the placement prediction model.
    
    Parameters:
    - X: Feature matrix
    - y_placement: Placement target
    
    Returns:
    - model: Trained RandomForestClassifier
    - scaler: Fitted StandardScaler
    """
    print("Training placement prediction model...")
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_placement, test_size=0.2, random_state=42, stratify=y_placement
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train model
    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_split=5,
        min_samples_leaf=2,
        random_state=42,
        class_weight='balanced'
    )
    
    model.fit(X_train_scaled, y_train)
    
    # Evaluate model
    y_pred = model.predict(X_test_scaled)
    accuracy = accuracy_score(y_test, y_pred)
    
    print(f"Placement model trained successfully!")
    print(f"   • Training samples: {len(X_train)}")
    print(f"   • Test accuracy: {accuracy:.3f}")
    print(f"   • Feature importance: {dict(zip(X.columns, np.round(model.feature_importances_, 3)))}")
    
    return model, scaler

def train_salary_model(X, y_placement, y_salary):
    """
    Train the salary prediction model (only for placed students).
    
    Parameters:
    - X: Feature matrix
    - y_placement: Placement target
    - y_salary: Salary target
    
    Returns:
    - model: Trained RandomForestRegressor
    - scaler: Fitted StandardScaler
    """
    print("Training salary prediction model...")
    
    # Filter for placed students only
    placed_mask = y_placement == 1
    X_placed = X[placed_mask]
    y_salary_placed = y_salary[placed_mask]
    
    if len(X_placed) < 10:
        raise ValueError("Not enough placed students to train salary model!")
    
    print(f"   • Training on {len(X_placed)} placed students")
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X_placed, y_salary_placed, test_size=0.2, random_state=42
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train model
    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=10,
        min_samples_split=5,
        min_samples_leaf=2,
        random_state=42
    )
    
    model.fit(X_train_scaled, y_train)
    
    # Evaluate model
    y_pred = model.predict(X_test_scaled)
    mse = mean_squared_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    
    print(f"Salary model trained successfully!")
    print(f"   • Training samples: {len(X_train)}")
    print(f"   • Test R² score: {r2:.3f}")
    print(f"   • Test RMSE: {np.sqrt(mse):.3f}")
    print(f"   • Feature importance: {dict(zip(X.columns, np.round(model.feature_importances_, 3)))}")
    
    return model, scaler

def save_model(model, scaler, filepath):
    """
    Save model and scaler in the required format.
    
    Parameters:
    - model: Trained model
    - scaler: Fitted scaler
    - filepath: Path to save the model
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    
    model_data = {
        'model': model,
        'scaler': scaler
    }
    
    with open(filepath, 'wb') as f:
        pickle.dump(model_data, f)
    
    print(f"Model saved to: {filepath}")

def validate_models():
    """
    Validate that saved models can be loaded and used for prediction.
    """
    print("Validating saved models...")
    
    try:
        # Load models
        with open('models/placement_model.pkl', 'rb') as f:
            placement_data = pickle.load(f)
        
        with open('models/salary_model.pkl', 'rb') as f:
            salary_data = pickle.load(f)
        
        # Test prediction with sample data
        sample_input = np.array([[75.5, 80.2, 78.9, 7.2, 6.8]])
        
        # Test placement model
        X_scaled = placement_data['scaler'].transform(sample_input)
        placement_pred = placement_data['model'].predict(X_scaled)[0]
        placement_prob = placement_data['model'].predict_proba(X_scaled)[0]
        
        # Test salary model
        X_scaled_salary = salary_data['scaler'].transform(sample_input)
        salary_pred = salary_data['model'].predict(X_scaled_salary)[0]
        
        print(f"Model validation successful!")
        print(f"   • Sample prediction - Placement: {placement_pred} (prob: {max(placement_prob):.3f})")
        print(f"   • Sample prediction - Salary: {salary_pred:.2f} LPA")
        
        return True
        
    except Exception as e:
        print(f"Model validation failed: {str(e)}")
        return False

def main():
    """
    Main training pipeline that generates dataset and trains models.
    """
    print("Starting ML Model Training Pipeline")
    print("=" * 50)
    
    try:
        # Step 1: Generate realistic dataset
        dataset = generate_realistic_dataset(n_samples=200, random_state=42)
        
        # Step 2: Save dataset
        dataset_path = "data/student_dataset.csv"
        save_dataset(dataset, dataset_path)
        
        # Step 3: Load and preprocess data
        X, y_placement, y_salary = load_and_preprocess_data(dataset_path)
        
        # Step 4: Train placement model
        placement_model, placement_scaler = train_placement_model(X, y_placement)
        
        # Step 5: Train salary model
        salary_model, salary_scaler = train_salary_model(X, y_placement, y_salary)
        
        # Step 6: Save models
        save_model(placement_model, placement_scaler, 'models/placement_model.pkl')
        save_model(salary_model, salary_scaler, 'models/salary_model.pkl')
        
        # Step 7: Validate models
        validation_success = validate_models()
        
        if validation_success:
            print("\n" + "=" * 50)
            print("Training pipeline completed successfully!")
            print("Models are ready for use with the Flask application")
            print("Run 'python app.py' to start the application")
        else:
            print("\n" + "=" * 50)
            print("Training completed but validation failed")
            print("Please check the model files")
            
    except Exception as e:
        print(f"\nTraining pipeline failed: {str(e)}")
        print("Please check the error and try again")
        raise

if __name__ == "__main__":
    main()