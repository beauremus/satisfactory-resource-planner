WITH RECURSIVE ProductionChain (item_id, quantity, is_raw) AS (
    -- Base case: The final product and its required quantity.
    SELECT T1.item_id,
        (T1.quantity / R1.product_rate) * T1.crafting_time,
        CASE
            WHEN T1.recipe_id IS NULL THEN 1
            ELSE 0
        END
    FROM (
            SELECT T3.id AS item_id,
                ? AS quantity,
                T4.recipe_id,
                T5.crafting_time
            FROM items AS T3
                LEFT JOIN recipe_outputs AS T4 ON T3.id = T4.item_id
                LEFT JOIN recipes AS T5 ON T4.recipe_id = T5.id
            WHERE T3.id = ?
        ) AS T1
        JOIN (
            SELECT T5.recipe_id,
                SUM(T5.quantity / T4.crafting_time) AS product_rate
            FROM recipe_outputs AS T5
                LEFT JOIN recipes AS T4 ON T5.recipe_id = T4.id
            GROUP BY T5.recipe_id
        ) AS R1 ON T1.recipe_id = R1.recipe_id
    UNION ALL
    -- Recursive step: Find all the ingredients for the items in the chain.
    SELECT T2.item_id,
        T2.quantity * P.quantity,
        CASE
            WHEN T4.id IS NULL THEN 1
            ELSE 0
        END
    FROM recipe_inputs AS T2
        JOIN ProductionChain AS P ON T2.recipe_id = P.item_id
        LEFT JOIN recipe_outputs AS T3 ON T2.item_id = T3.item_id
        LEFT JOIN recipes AS T4 ON T3.recipe_id = T4.id
    WHERE P.is_raw = 0
) -- Final aggregation: sum up all quantities for items marked as raw resources.
SELECT T1.display_name,
    SUM(T2.quantity) AS total_quantity
FROM items AS T1
    JOIN ProductionChain AS T2 ON T1.id = T2.item_id
WHERE T2.is_raw = 1
GROUP BY T1.display_name;