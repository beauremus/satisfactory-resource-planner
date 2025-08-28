package main

import (
	"database/sql"
	"fmt"
	"io/ioutil"
	"log"
	"os"

	_ "github.com/mattn/go-sqlite3"
	"github.com/pelletier/go-toml"
)

// Define the Go structs that match the TOML file's structure.
type ProductionGoal struct {
	Item     string  `toml:"item"`
	Quantity float64 `toml:"quantity"`
}

type Goals struct {
	Production ProductionGoal `toml:"production"`
}

type Config struct {
	Goals Goals `toml:"goals"`
}

// runCalculation executes the recursive back-calculation query.
func runCalculation(db *sql.DB, targetItemDisplayName string, targetQuantity float64) error {
	// Step 1: Find the item's internal ID from its display name.
	var targetItemID string
	err := db.QueryRow("SELECT id FROM items WHERE display_name = ?", targetItemDisplayName).Scan(&targetItemID)
	if err != nil {
		if err == sql.ErrNoRows {
			return fmt.Errorf("item not found: %s", targetItemDisplayName)
		}
		return fmt.Errorf("error finding item ID: %w", err)
	}

	// Step 2: Use the internal ID to run the full back-calculation query.
	fmt.Printf("Running recursive query for item ID: %s, quantity: %.2f\n", targetItemID, targetQuantity)
	query := `
		WITH RECURSIVE ProductionChain (item_id, quantity_needed, depth) AS (
		  -- Base case: Start with the target item and quantity.
		  SELECT ?, ?, 0

		  UNION ALL

		  -- Recursive step: Find the ingredients for the items in the previous step.
		  SELECT
		    ri.item_id,
		    -- Calculate how much of the ingredient is needed per the recipe ratio.
		    (pc.quantity_needed / ro.quantity) * ri.quantity,
		    pc.depth + 1
		  FROM ProductionChain pc
		  -- Join to find the single, default recipe that produces the current item.
		  JOIN recipe_outputs ro ON pc.item_id = ro.item_id
		  JOIN recipes r ON ro.recipe_id = r.id
		  -- Join to find the inputs for that recipe.
		  JOIN recipe_inputs ri ON r.id = ri.recipe_id
		  WHERE
		    -- This subquery ensures we only use the "best" default recipe for the specific item.
		    r.id = (
		      SELECT r2.id
		      FROM recipes r2
		      JOIN recipe_outputs ro2 ON r2.id = ro2.recipe_id
		      WHERE ro2.item_id = pc.item_id AND r2.is_alternate = 0
		      ORDER BY r2.crafting_time ASC, r2.id ASC
		      LIMIT 1
		    )
		    AND pc.depth < 20 -- Safety limit to prevent infinite recursion.
		)
		-- Final step: Return aggregated quantities for all intermediate parts and raw resources (exclude the base target itself).
		SELECT
		  i.display_name,
		  i.type,
		  SUM(pc.quantity_needed) AS total_quantity,
		  MIN(pc.depth) AS min_depth
		FROM ProductionChain pc
		JOIN items i ON pc.item_id = i.id
		WHERE pc.depth > 0
		GROUP BY i.display_name, i.type
		ORDER BY min_depth ASC, i.display_name ASC;
	`
	rows, err := db.Query(query, targetItemID, targetQuantity)
	if err != nil {
		return fmt.Errorf("error executing query: %w", err)
	}
	defer rows.Close()

	fmt.Printf("\n--- Required Resources for %.2f %s ---\n", targetQuantity, targetItemDisplayName)
	for rows.Next() {
		var displayName string
		var itemType string
		var totalQuantity float64
		var minDepth int
		if err := rows.Scan(&displayName, &itemType, &totalQuantity, &minDepth); err != nil {
			return fmt.Errorf("error scanning result: %w", err)
		}
		// Print intermediate parts first (Part) then raw materials, along with a depth hint.
		fmt.Printf("- %s (%s): %.2f per minute [min depth %d]\n", displayName, itemType, totalQuantity, minDepth)
	}

	if err := rows.Err(); err != nil {
		return fmt.Errorf("row iteration error: %w", err)
	}
	return nil
}

func main() {
	if len(os.Args) < 2 {
		log.Fatal("Usage: srm <input_file.toml>")
	}
	inputFile := os.Args[1]

	// Step 1: Parse the TOML file to get the goal.
	var config Config
	data, err := ioutil.ReadFile(inputFile)
	if err != nil {
		log.Fatalf("Error reading TOML file: %v", err)
	}
	if err := toml.Unmarshal(data, &config); err != nil {
		log.Fatalf("Error parsing TOML file: %v", err)
	}

	// Step 2: Connect to the database.
	db, err := sql.Open("sqlite3", "srm_data.db")
	if err != nil {
		log.Fatalf("Error connecting to database: %v", err)
	}
	defer db.Close()

	// Step 3: Run the calculation using the parsed TOML values.
	err = runCalculation(db, config.Goals.Production.Item, config.Goals.Production.Quantity)
	if err != nil {
		log.Fatalf("Calculation failed: %v", err)
	}
}