# Satisfactory Resource Planner (SyRuP)

Welcome to the Satisfactory Resource Planner. This is a command-line tool designed to help players of the game *Satisfactory* plan their factories by calculating the raw resource requirements for a given production goal.

The project is built around a key design principle: the production chain for any item can be modeled as a recursive tree. The tool takes a final product (like **Reinforced Iron Plates**) and a desired quantity as input and then calculates all the raw materials needed to produce it.

---

## Key Features

* **Recursive Calculation:** The tool uses a recursive query to trace the production chain from a finished product all the way back to the raw resources.
* **Data-Driven Design:** The tool's core data is stored in an SQLite database, making it easy to update or modify as the game's recipes change.
* **Simple Configuration:** Production goals are specified in a simple `.toml` configuration file, allowing for easy and repeatable calculations.

---

## Project Design

The project is comprised of two primary components: a Python script and a Go application.

### Python Script (`populate_db.py`)

This script is responsible for populating the SQLite database with game data. It parses a `Docs.json` file, which is a dump of the game's internal data.

* **Database Schema:** The script creates a simple, normalized database schema with four tables:
  * `items`: Stores all items in the game.
    * `recipes`: Stores information about each crafting recipe.
  * `recipe_inputs`: A many-to-many table linking recipes to their required input items.
  * `recipe_outputs`: A many-to-many table linking recipes to their output items.
* **Parsing Logic:** The script uses regular expressions to parse serialized item and quantity strings from the `Docs.json` file. It also correctly handles the `UTF-16` file encoding.

### Go Application (`srp`)

This is the core of the tool. It reads the user's production goal from an `input.toml` file and performs the resource calculation.

* **TOML Configuration:** The application uses the `pelletier/go-toml` library to read a simple configuration file that specifies the desired item and quantity.
* **Recursive SQL Query:** The heart of the application is a **Common Table Expression (CTE)** that recursively queries the database to find all raw resources in the production chain. The query is designed to handle multiple inputs and outputs per recipe and correctly calculates the required quantities for each ingredient.
* **Output:** The program outputs a clear summary to the console, showing the total quantity of each raw resource required per minute to meet the production goal.

---

## Getting Started

### Prerequisites

* Go
* Python 3
* `Docs.json` file (can be obtained from the game, not included in the repository)

### Building and Running

1. **Clone the repository:**
    `git clone https://github.com/yourusername/satisfactory-resource-planner.git`

2. **Populate the database:**
    Place the `Docs.json` file in the project's root directory, then run the Python script.
    `python3 populate_db.py`

3. **Build the Go application:**
    `go build`

4. **Run the application:**
    Edit the `input.toml` file to specify your production goal, then run the program.
    `./srp input.toml`
