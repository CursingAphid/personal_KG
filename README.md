# Personal Knowledge Graph with LLM Integration

A Streamlit-based chat interface that connects Large Language Models (LLMs) to a personal knowledge graph using GraphDB and SPARQL queries.

## 🌟 Features

- **Chat Interface**: Natural language questions about your personal data
- **Function Calling**: LLM generates and executes SPARQL queries dynamically
- **Knowledge Graph**: RDF-based personal data storage with GraphDB
- **SPARQL Queries**: Direct query interface for advanced users
- **Continent Support**: Geographic data with continent relationships

## 🏗️ Architecture

```
User Question → LLM (OpenAI) → SPARQL Query → GraphDB → Results → Natural Language Response
```

## 📊 Data Model

### Classes
- `ex:Person` - People (e.g., Milan)
- `ex:Country` - Countries visited
- `ex:Continent` - Geographic continents
- `ex:VideoGame` - Video games played

### Properties
- `ex:visited` - Person visited Country
- `ex:played` - Person played VideoGame
- `ex:locatedIn` - Country located in Continent

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- GraphDB (running on localhost:7200)
- OpenAI API key

### Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd personal-knowledge-graph
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your OpenAI API key
   ```

4. **Set up GraphDB**
   - Start GraphDB
   - Create a new repository
   - Import `RDF/personal_kg_schema.ttl` (schema)
   - Import `RDF/personal_kg_data.ttl` (data)

5. **Run the application**
   ```bash
   streamlit run kg_streamlit_app.py
   ```

## 📁 Project Structure

```
personal-knowledge-graph/
├── RDF/
│   ├── personal_kg_schema.ttl    # RDF Schema definitions
│   └── personal_kg_data.ttl      # Personal data instances
├── kg_streamlit_app.py           # Main Streamlit application
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variables template
└── README.md                     # This file
```

## 💬 Usage Examples

### Chat Interface
- "How many countries has Milan visited?"
- "Which countries in Europe has Milan visited?"
- "What video games has Milan played?"

### SPARQL Queries
```sparql
PREFIX ex: <http://example.org/mygraph#>
SELECT ?country WHERE {
  ex:me ex:visited ?country .
  ?country ex:locatedIn ex:Europe .
}
```

## 🔧 Configuration

### GraphDB Settings
- **URL**: `http://localhost:7200`
- **Repository**: `personal-kg` (or your preferred name)
- **Base URI**: `http://example.org/mygraph#`

### OpenAI Settings
- **Model**: `gpt-3.5-turbo`
- **API Key**: Set in `.env` file as `OPENAI_API_KEY`

## 📝 Adding Your Data

1. **Edit `RDF/personal_kg_data.ttl`**
2. **Add new countries, continents, or relationships**
3. **Re-import into GraphDB**
4. **Test with the chat interface**

## 🛠️ Development

### Adding New Data Types
1. Update `RDF/personal_kg_schema.ttl` with new classes/properties
2. Add instances in `RDF/personal_kg_data.ttl`
3. Update the LLM system prompt in `kg_streamlit_app.py`
4. Re-import data into GraphDB

### Customizing the LLM
- Modify the system prompt in `FunctionCallingLLM.query_with_functions()`
- Add new function schemas for different query types
- Adjust response formatting in `results_to_natural_language()`

## 📄 License

MIT License - see LICENSE file for details

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📞 Support

For questions or issues, please open a GitHub issue.
