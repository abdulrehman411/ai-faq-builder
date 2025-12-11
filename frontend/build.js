// Build script for Netlify
// This script injects environment variables into the config.js file

const fs = require('fs');
const path = require('path');

// Get API URL from environment variable (set in Netlify)
const API_URL = process.env.API_URL || 'http://localhost:8000';

// Read the config.js file
const configPath = path.join(__dirname, 'config.js');
let configContent = fs.readFileSync(configPath, 'utf8');

// Replace the API_URL with the environment variable
configContent = configContent.replace(
    /window\.API_URL = .*?;/,
    `window.API_URL = '${API_URL}';`
);

// Write the updated config
fs.writeFileSync(configPath, configContent, 'utf8');

console.log(`✅ Config updated with API_URL: ${API_URL}`);

