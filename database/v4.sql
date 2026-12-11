ALTER TABLE products ADD COLUMN warranty_months INTEGER CHECK (warranty_months > 0);
ALTER TABLE retail_observations ADD COLUMN warranty_months INTEGER CHECK (warranty_months > 0);
