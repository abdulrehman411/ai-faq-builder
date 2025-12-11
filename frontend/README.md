# AI FAQ Builder - Frontend

A modern, responsive frontend for the AI FAQ Builder application, designed to be deployed on Netlify.

## Features

- 🎨 Modern, clean UI matching the design specifications
- 📱 Fully responsive design
- 🔄 Real-time progress tracking
- 📄 Multiple export formats (CSV, JSON, PDF)
- 🚀 One-click deployment code generation
- 📁 File upload support
- 🌐 URL-based content ingestion

## Setup

### Local Development

1. Make sure your FastAPI backend is running on `http://localhost:8000`

2. Open `index.html` in a browser, or use a local server:

```bash
# Using Python
python -m http.server 8080

# Using Node.js
npx serve
```

3. Open `http://localhost:8080` in your browser

### Configuration

The API URL is configured in `config.js`. By default, it uses:
- Local: `http://localhost:8000`
- Production: Set via environment variable `API_URL` in Netlify (automatically injected during build)

## Netlify Deployment

### Option 1: Deploy via Netlify UI

1. Go to [Netlify](https://www.netlify.com/)
2. Drag and drop the `frontend` folder to Netlify
3. Add environment variable `API_URL` with your backend API URL
4. Deploy!

### Option 2: Deploy via Git

1. Push your code to GitHub/GitLab
2. Connect your repository to Netlify
3. Set build directory to `frontend`
4. Add environment variable `API_URL`
5. Deploy!

### Environment Variables

- `API_URL`: Your FastAPI backend URL (e.g., `https://your-api.herokuapp.com`)

## File Structure

```
frontend/
├── index.html          # Main HTML file
├── config.js          # Configuration (API URL)
├── build.js           # Build script for Netlify
├── package.json       # Node.js package file
├── css/
│   └── styles.css     # All styling
├── js/
│   └── app.js         # Application logic
└── README.md          # This file
```

## API Endpoints Used

- `POST /build_faq` - Generate FAQs from URL
- `POST /build_faq_upload` - Generate FAQs from uploaded files
- `GET /health` - Health check

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)

## License

© 2024 FAQ Builder. All rights reserved.

