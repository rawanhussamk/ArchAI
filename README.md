# ArchAI — AI-Powered Interior Design System

**Transform floorplans into intelligent interior design concepts.**

ArchAI is an AI-powered interior design system that combines room geometry analysis, furniture retrieval, spatial validation, and AI-generated visualization to turn a floorplan and a user's design prompt into an interior design concept.

## Overview

Traditional interior design workflows can require significant manual effort to interpret floorplans, select furniture, and explore design ideas.

ArchAI explores how AI can support this process through a pipeline that connects:

- **Floorplan understanding:** Processes uploaded floorplan geometry.
- **Room selection:** Identifies available rooms for the design process.
- **Prompt understanding:** Interprets the user's interior design requirements.
- **Furniture retrieval:** Retrieves relevant furniture from a structured catalogue.
- **Spatial validation:** Checks furniture placement against room geometry and clearance constraints.
- **AI visualization:** Generates a visual representation of the proposed interior design.

## How It Works

1. **Upload a floorplan** — Provide a JSON file containing floorplan geometry.
2. **Select a room** — Choose the room to redesign.
3. **Describe your vision** — Enter a custom design prompt describing the desired style and requirements.
4. **Generate a layout** — The system retrieves furniture and generates a spatially validated arrangement.
5. **Visualize the result** — An AI image-generation model produces an interior design visualization.

## System Architecture

```text
User
 |
 v
Frontend — React + Vite
 |
 v
Backend — Python API
 |
 v
ArchAI Pipeline
 |
 +--> Geometry Processing
 |
 +--> Prompt Understanding
 |
 +--> Furniture Catalogue Retrieval
 |
 +--> Furniture Footprint Generation
 |
 +--> Spatial Validation
 |
 +--> Layout Generation
 |
 v
Layout Export
 |
 v
AI Visualization
 |
 v
Design Result
```

## Technology Stack

| Area | Technologies |
|---|---|
| Programming | Python, JavaScript |
| Frontend | React, Vite, CSS |
| Backend | Python API |
| AI / ML | Prompt understanding, AI image generation |
| Computer Geometry | Geometry processing, spatial validation |
| Data | JSON |
| Development | Jupyter Notebook, Git, GitHub |

## Project Structure

```text
ArchAI/
├── backend/
│   ├── services/
│   ├── main.py
│   ├── routes.py
│   └── config.py
├── frontend/
│   └── src/
├── notebooks/
├── data/
│   ├── geometry/
│   └── processed/
├── src/
│   ├── catalogue/
│   ├── generation/
│   ├── geometry/
│   ├── layout/
│   ├── pipeline/
│   └── prompt/
├── tests/
├── requirements.txt
└── README.md
```

## Current MVP Scope

The current implementation demonstrates the core workflow:

- Floorplan geometry processing.
- Room-based design requests.
- Custom design prompts.
- Furniture catalogue retrieval.
- Furniture placement and spatial validation.
- Layout export.
- AI-generated interior visualization.

**Current limitations:** The furniture catalogue and placement capabilities are still limited. Generated visualizations are conceptual images and are not guaranteed to reproduce the exact geometry or furniture positions of the validated layout.

## Future Improvements

- Expand furniture catalogue coverage.
- Support more room types and furniture categories.
- Improve the connection between validated layouts and generated images.
- Add more advanced spatial optimization.
- Improve the end-to-end user experience.
- Deploy the application for public access.

## Getting Started

### Prerequisites

- Python
- Node.js and npm
- Git

### Installation

Clone the repository:

```bash
git clone https://github.com/rawanhussamk/ArchAI.git
cd ArchAI
```

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Install frontend dependencies:

```bash
cd frontend
npm install
```

### Environment Variables

Create a `.env` file in the project root and configure the API credentials required by the project.

Use `.env.example` as a reference.

**Never commit your actual `.env` file or API credentials.**

### Running the Application

Backend and frontend startup commands should be added here after confirming the final API entry point and configuration.

## Project Goal

ArchAI explores the integration of artificial intelligence, computer geometry, and software engineering to make interior design workflows more accessible and intelligent.

---

**Developed as an AI engineering project.**

GitHub: [rawanhussamk](https://github.com/rawanhussamk)
