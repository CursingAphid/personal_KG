#!/usr/bin/env python3
"""
Streamlit Knowledge Graph Chat Interface
Interactive chat with your personal knowledge graph
"""

import streamlit as st
import requests
import json
import os
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, continue without it

# Industry standard LLM imports
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


@dataclass
class SPARQLResult:
    """Represents a SPARQL query result"""
    bindings: List[Dict[str, Any]]
    success: bool
    error: str = ""

class GraphDBConnector:
    """Connects to GraphDB SPARQL endpoint"""
    
    def __init__(self, base_url: str = "http://localhost:7200", repository: str = "personal-kg"):
        self.base_url = base_url
        self.repository = repository
        self.sparql_endpoint = f"{base_url}/repositories/{repository}"
    
    def query(self, sparql_query: str) -> SPARQLResult:
        """Execute a SPARQL query against GraphDB"""
        try:
            headers = {
                'Accept': 'application/sparql-results+json',
                'Content-Type': 'application/sparql-query'
            }
            
            response = requests.post(
                self.sparql_endpoint,
                data=sparql_query,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                bindings = result.get('results', {}).get('bindings', [])
                return SPARQLResult(bindings=bindings, success=True)
            else:
                return SPARQLResult(
                    bindings=[], 
                    success=False, 
                    error=f"HTTP {response.status_code}: {response.text}"
                )
                
        except Exception as e:
            return SPARQLResult(
                bindings=[], 
                success=False, 
                error=str(e)
            )


class FunctionCallingLLM:
    """Industry standard: Function calling with OpenAI"""
    
    def __init__(self, api_key: str = "", model: str = "gpt-3.5-turbo"):
        self.model = model
        self.client = None
        
        if api_key and OPENAI_AVAILABLE:
            try:
                self.client = OpenAI(api_key=api_key)
                print(f"✅ OpenAI client initialized with {model}")
            except Exception as e:
                print(f"❌ OpenAI error: {e}")
    
    def query_with_functions(self, question: str, graphdb: GraphDBConnector) -> Dict[str, str]:
        """Industry standard: Function calling approach"""
        
        if not self.client:
            return {"response": "OpenAI client not available. Please set your API key.", "sparql_query": "No query generated"}
        
        # Define function schema (industry standard)
        functions = [
            {
                "name": "query_knowledge_graph",
                "description": "Query the personal knowledge graph using SPARQL to get information about Milan's travels and activities",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sparql_query": {
                            "type": "string",
                            "description": "SPARQL query to execute against the knowledge graph. Always include PREFIX ex: <http://example.org/mygraph#>"
                        }
                    },
                    "required": ["sparql_query"]
                }
            }
        ]
        
        try:
            # Call LLM with function calling
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": """You are a knowledge graph assistant for Milan's personal data. You can ONLY query information that exists in this knowledge graph:

                    Available data:
                    - Countries visited: ex:me ex:visited ?country  
                    - Video games played: ex:me ex:played ?game
                    - Country locations: ?country ex:locatedIn ?continent

                    CRITICAL SPARQL RULES:
                    - All entities are URIs (ex:Brazil, ex:Spain, ex:Zelda) NOT strings
                    - Use direct URI matching: ex:me ex:visited ex:Brazil
                    - For yes/no questions, use ASK queries: ASK WHERE { ex:me ex:visited ex:Brazil }
                    - For filtering, compare URIs to URIs: FILTER (?country = ex:Brazil)
                    - NEVER use string literals like "Brazil" for entity matching
                    - Use rdfs:label for string-based filtering: FILTER (?label = "Brazil")

                    DO NOT use external data sources or Wikidata. Only query the data that exists in this knowledge graph.

                    Always use the query_knowledge_graph function to get data. Always include the PREFIX in your SPARQL queries."""},
                    {"role": "user", "content": question}
                ],
                functions=functions,
                function_call={"name": "query_knowledge_graph"}
            )
            
            message = response.choices[0].message
            
            # Check if function was called
            if message.function_call:
                function_name = message.function_call.name
                function_args = json.loads(message.function_call.arguments)
                
                if function_name == "query_knowledge_graph":
                    # Execute SPARQL query
                    sparql_query = function_args["sparql_query"]
                    result = graphdb.query(sparql_query)
                    
                    if result.success:
                        # Format results for LLM
                        formatted_results = []
                        for binding in result.bindings:
                            formatted_results.append({k: v.get('value', '') for k, v in binding.items()})
                        
                        # Get final response from LLM
                        final_response = self.client.chat.completions.create(
                            model=self.model,
                            messages=[
                                {"role": "system", "content": "You are an expert in Milan's personal data. Answer questions directly and naturally. Never mention knowledge graphs, data, results, or technical details. Just give simple, direct answers."},
                                {"role": "user", "content": f"Question: {question}\nData: {formatted_results}\nAnswer the question directly."}
                            ]
                        )
                        
                        return {"response": final_response.choices[0].message.content, "sparql_query": sparql_query}
                    else:
                        error_response = f"❌ SPARQL Query Failed:\n\n**Error Details:**\n```\n{result.error}\n```\n\n**Generated Query:**\n```sparql\n{sparql_query}\n```"
                        return {"response": error_response, "sparql_query": sparql_query}
            
            # LLM didn't call function - this should not happen with forced function calling
            return {"response": "I need to query your knowledge graph to answer that question. Please try again.", "sparql_query": "No query generated"}
            
        except Exception as e:
            error_response = f"❌ OpenAI Error:\n\n**Error Details:**\n```\n{str(e)}\n```\n\n**Troubleshooting:**\n- Check your OpenAI API key\n- Verify API key has sufficient credits\n- Check OpenAI service status"
            return {"response": error_response, "sparql_query": "No query generated"}

class KnowledgeGraphChat:
    """Knowledge Graph Chat Interface with Function Calling"""
    
    def __init__(self):
        self.graphdb = GraphDBConnector()
        self.function_llm = None
        
        # Initialize OpenAI function calling LLM if API key is available
        if OPENAI_AVAILABLE:
            # Check for API key in environment (.env file or system env)
            api_key = os.getenv('OPENAI_API_KEY') or os.getenv('OPEN_AI_KEY')
            if api_key:
                self.function_llm = FunctionCallingLLM(api_key)
                print(f"✅ OpenAI API key loaded from environment")
            else:
                print("ℹ️ No OpenAI API key found in environment")
    
    def question_to_sparql(self, question: str, chat_history: Optional[List[Dict]] = None) -> str:
        """Convert natural language question to SPARQL query with context awareness"""
        question_lower = question.lower()
        
        # Get context from recent chat history
        context = ""
        if chat_history:
            recent_messages = chat_history[-3:]  # Last 3 messages for context
            context = " ".join([msg["content"].lower() for msg in recent_messages])
        
        # Combine current question with context
        # full_context = f"{context} {question_lower}"  # Currently unused
        
        # Enhanced pattern matching with context awareness
        if "cities" in question_lower and "brazil" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT ?city ?cityLabel WHERE {
                ex:me ex:visitedCity ?city .
                ?city ex:locatedIn ex:Brazil .
                ?city rdfs:label ?cityLabel .
            }
            """
        
        elif "countries" in question_lower and "visited" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT ?country ?countryLabel WHERE {
                ex:me ex:visited ?country .
                ?country rdfs:label ?countryLabel .
            }
            """
        
        elif "games" in question_lower or "video games" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT ?game ?gameLabel WHERE {
                ex:me ex:played ?game .
                ?game rdfs:label ?gameLabel .
            }
            """
        
        elif "visited" in question_lower and "cities" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT ?city ?cityLabel ?country ?countryLabel WHERE {
                ex:me ex:visitedCity ?city .
                ?city rdfs:label ?cityLabel .
                ?city ex:locatedIn ?country .
                ?country rdfs:label ?countryLabel .
            }
            """
        
        # Context-aware patterns for follow-up questions
        elif "cities" in question_lower and ("visited" in context or "milan" in context):
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT ?city ?cityLabel ?country ?countryLabel WHERE {
                ex:me ex:visitedCity ?city .
                ?city rdfs:label ?cityLabel .
                ?city ex:locatedIn ?country .
                ?country rdfs:label ?countryLabel .
            }
            """
        
        elif "how many" in question_lower and "cities" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT (COUNT(DISTINCT ?city) AS ?cityCount) WHERE {
                ex:me ex:visitedCity ?city .
            }
            """
        
        elif "how many" in question_lower and "countries" in question_lower:
            return """
            PREFIX ex: <http://example.org/mygraph#>
            SELECT (COUNT(DISTINCT ?country) AS ?countryCount) WHERE {
                ex:me ex:visited ?country .
            }
            """
        
        return ""
    
    def results_to_natural_language(self, question: str, bindings: List[Dict]) -> str:
        """Convert SPARQL results to natural language response"""
        
        # Handle count queries
        if "how many" in question.lower():
            if "cities" in question.lower():
                count = bindings[0].get('cityCount', {}).get('value', '0') if bindings else '0'
                return f"Milan visited {count} cities total."
            elif "countries" in question.lower():
                count = bindings[0].get('countryCount', {}).get('value', '0') if bindings else '0'
                return f"Milan visited {count} countries total."
        
        if "cities" in question.lower() and "brazil" in question.lower():
            cities = [binding.get('cityLabel', {}).get('value', 'Unknown') for binding in bindings]
            return f"Milan visited {len(cities)} cities in Brazil: {', '.join(cities)}."
        
        elif "countries" in question.lower():
            countries = [binding.get('countryLabel', {}).get('value', 'Unknown') for binding in bindings]
            return f"Milan visited {len(countries)} countries: {', '.join(countries)}."
        
        elif "games" in question.lower():
            games = [binding.get('gameLabel', {}).get('value', 'Unknown') for binding in bindings]
            return f"Milan played {len(games)} video games: {', '.join(games)}."
        
        elif "cities" in question.lower():
            results = []
            for binding in bindings:
                city = binding.get('cityLabel', {}).get('value', 'Unknown')
                country = binding.get('countryLabel', {}).get('value', 'Unknown')
                results.append(f"{city} (in {country})")
            return f"Milan visited {len(results)} cities: {', '.join(results)}."
        
        return f"Found {len(bindings)} results for your question."
    
    def ask_question(self, question: str, chat_history: Optional[List[Dict]] = None) -> Dict[str, str]:
        """Ask a question using OpenAI function calling"""
        
        # Debug: Print that ask_question was called
        print(f"DEBUG: ask_question called with: '{question}'")
        
        # Use OpenAI function calling if available
        if self.function_llm:
            print("DEBUG: Using OpenAI function calling")
            # Return the dict from FunctionCallingLLM directly (contains response and sparql_query)
            return self.function_llm.query_with_functions(question, self.graphdb)
        
        print("DEBUG: Using pattern matching fallback")
        
        # Fallback to pattern matching (basic)
        sparql_query = self.question_to_sparql(question, chat_history)
        
        if not sparql_query:
            return {"response": "I couldn't understand your question. Please try asking about your visits, games, or cities.", "sparql_query": "No query generated"}
        
        # Debug: Print the pattern matching SPARQL query
        print(f"DEBUG PATTERN MATCHING: Generated SPARQL: {sparql_query}")
        
        # Execute SPARQL query
        result = self.graphdb.query(sparql_query)
        
        # Debug: Print the result
        print(f"DEBUG PATTERN MATCHING: Query result: success={result.success}, bindings={result.bindings}")
        
        if not result.success:
            error_response = f"❌ Knowledge Graph Query Failed:\n\n**Error Details:**\n```\n{result.error}\n```\n\n**Generated Query:**\n```sparql\n{sparql_query}\n```\n\n**Troubleshooting:**\n- Check if GraphDB is running\n- Verify repository name is correct\n- Check SPARQL syntax"
            return {"response": error_response, "sparql_query": sparql_query}
        
        # Convert results to natural language
        if not result.bindings:
            return {"response": "I couldn't find any information about that in your knowledge graph.", "sparql_query": sparql_query}
        
        # Debug: Print what we're passing to results_to_natural_language
        print(f"DEBUG PATTERN MATCHING: Calling results_to_natural_language with question='{question}', bindings={result.bindings}")
        
        response = self.results_to_natural_language(question, result.bindings)
        
        # Debug: Print the final response
        print(f"DEBUG PATTERN MATCHING: Final response: {response}")
        
        return {"response": response, "sparql_query": sparql_query}
    

def main():
    """Main Streamlit app"""
    
    # Page config
    st.set_page_config(
        page_title="Personal Knowledge Graph",
        page_icon="🧠",
        layout="wide"
    )
    
    # Initialize chat
    if 'chat' not in st.session_state:
        st.session_state.chat = KnowledgeGraphChat()
    
    # Header
    st.title("🧠 Personal Knowledge Graph")
    st.markdown("Query your personal data stored in GraphDB")
    
    # Sidebar for status
    with st.sidebar:
        st.header("📊 Status")
        
        # Test GraphDB connection
        test_result = st.session_state.chat.graphdb.query("SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1")
        
        if test_result.success:
            st.success("✅ GraphDB Connected")
        else:
            st.error("❌ GraphDB Connection Failed")
            st.code(test_result.error, language="text")
            st.markdown("**Troubleshooting:**")
            st.markdown("- Start GraphDB: `cd /Applications/GraphDB && ./bin/graphdb`")
            st.markdown("- Check if GraphDB is running on http://localhost:7200")
            st.markdown("- Verify repository 'personal-kg' exists")
            st.markdown("- Import your TTL files into GraphDB")
        
        # LLM Status
        if st.session_state.chat.function_llm:
            st.success("✅ OpenAI Function Calling Ready")
            st.info("Using GPT-3.5-turbo with function calling")
        else:
            st.success("✅ Pattern Matching Ready")
            st.info("Using SPARQL pattern matching (basic but reliable)")
        
        # API Key input
        st.markdown("---")
        st.header("🔑 OpenAI API Key")
        
        api_key = st.text_input(
            "Enter your OpenAI API key:",
            type="password",
            help="Get your API key from https://platform.openai.com/api-keys"
        )
        
        if api_key:
            if st.button("🚀 Enable Function Calling"):
                # Set API key in environment
                import os
                os.environ['OPENAI_API_KEY'] = api_key
                
                # Reinitialize with function calling
                st.session_state.chat.function_llm = FunctionCallingLLM(api_key)
                st.success("✅ Function calling enabled!")
                st.rerun()
        
        if st.session_state.chat.function_llm:
            st.success("🎉 Paid function calling is active!")
            st.markdown("**Benefits:**")
            st.markdown("- 🧠 Dynamic SPARQL generation")
            st.markdown("- 🔍 Complex query understanding")
            st.markdown("- 💬 Natural conversation")
        
        
        st.markdown("---")
        st.header("💡 Example Questions")
        st.markdown("""
        - Which cities in Brazil did Milan visit?
        - What countries has Milan visited?
        - What video games has Milan played?
        - How many cities has Milan visited?
        """)
    
    # Create tabs
    tab1, tab2 = st.tabs(["💬 Chat Bot", "🔍 SPARQL Queries"])
    
    # Tab 1: Chat Bot
    with tab1:
        st.header("💬 Chat with Your Knowledge Graph")
        st.markdown("Ask questions in natural language about your personal data!")
        
        # Chat history
        if 'messages' not in st.session_state:
            st.session_state.messages = []
        
        # Display chat history
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                # Handle both old format (string) and new format (dict with response/sparql_query)
                content = message["content"]
                if isinstance(content, dict):
                    # New format: content is a dict with 'response' and 'sparql_query'
                    st.markdown(content["response"])
                    if "sparql_query" in content:
                        with st.expander("🔍 View SPARQL Query", expanded=False):
                            st.code(content["sparql_query"], language="sparql")
                else:
                    # Old format: content is just a string
                    st.markdown(content)
                    # Show SPARQL query for assistant messages if available (old format)
                    if message["role"] == "assistant" and "sparql_query" in message:
                        with st.expander("🔍 View SPARQL Query", expanded=False):
                            st.code(message["sparql_query"], language="sparql")
        
    
    # Chat input (outside tabs)
    if prompt := st.chat_input("Ask a question about your knowledge graph..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                result = st.session_state.chat.ask_question(prompt, st.session_state.messages)
            st.markdown(result["response"])
            
            # Show SPARQL query for new response
            with st.expander("🔍 View SPARQL Query", expanded=False):
                st.code(result["sparql_query"], language="sparql")
        
        # Add assistant message
        st.session_state.messages.append({"role": "assistant", "content": result["response"], "sparql_query": result["sparql_query"]})
    
    # Tab 2: SPARQL Queries
    with tab2:
        st.header("🔍 Direct SPARQL Queries")
        st.markdown("Execute SPARQL queries directly against your knowledge graph")
        
        # Status sidebar
        with st.sidebar:
            st.header("📊 Connection Status")
            
            # Test GraphDB connection
            test_result = st.session_state.chat.graphdb.query("SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 1")
            
            if test_result.success:
                st.success("✅ GraphDB Connected")
                st.info(f"Repository: personal-kg")
            else:
                st.error("❌ GraphDB Connection Failed")
                st.code(test_result.error, language="text")
                st.markdown("**Troubleshooting:**")
                st.markdown("- Start GraphDB: `cd /Applications/GraphDB && ./bin/graphdb`")
                st.markdown("- Check if GraphDB is running on http://localhost:7200")
                st.markdown("- Verify repository 'personal-kg' exists")
            
            st.markdown("---")
            st.header("📝 Query Examples")
            
            # Example queries
            example_queries = {
                "Cities in Brazil": """PREFIX ex: <http://example.org/mygraph#>
SELECT ?city ?cityLabel WHERE {
    ex:me ex:visitedCity ?city .
    ?city ex:locatedIn ex:Brazil .
    ?city rdfs:label ?cityLabel .
}""",
                "All Countries Visited": """PREFIX ex: <http://example.org/mygraph#>
SELECT ?country ?countryLabel WHERE {
    ex:me ex:visited ?country .
    ?country rdfs:label ?countryLabel .
}""",
                "Count Cities": """PREFIX ex: <http://example.org/mygraph#>
SELECT (COUNT(DISTINCT ?city) AS ?cityCount) WHERE {
    ex:me ex:visitedCity ?city .
}""",
                "All Relationships": """PREFIX ex: <http://example.org/mygraph#>
SELECT ?subject ?predicate ?object WHERE {
    ex:me ?predicate ?object .
}"""
            }
            
            for name, query in example_queries.items():
                if st.button(f"📋 {name}", use_container_width=True):
                    st.session_state.example_query = query
                    st.rerun()
        
        # Main query interface
        col1, col2 = st.columns([3, 1])
        
        with col1:
            # SPARQL query input
            default_query = """PREFIX ex: <http://example.org/mygraph#>
SELECT ?city ?cityLabel WHERE {
    ex:me ex:visitedCity ?city .
    ?city ex:locatedIn ex:Brazil .
    ?city rdfs:label ?cityLabel .
}"""
            
            # Use example query if selected
            if 'example_query' in st.session_state:
                default_query = st.session_state.example_query
                del st.session_state.example_query
            
            sparql_query = st.text_area(
                "Enter SPARQL query:",
                height=300,
                value=default_query,
                help="Write your SPARQL query here. Use the examples in the sidebar for reference."
            )
        
        with col2:
            st.markdown("### Execute Query")
            
            if st.button("🚀 Execute", use_container_width=True, type="primary"):
                st.session_state.execute_query = sparql_query
                st.rerun()
            
            if st.button("🗑️ Clear Query", use_container_width=True):
                st.session_state.execute_query = None
                st.rerun()
        
        # Execute query and display results
        if 'execute_query' in st.session_state and st.session_state.execute_query:
            with st.spinner("Executing query..."):
                result = st.session_state.chat.graphdb.query(st.session_state.execute_query)
                
                if result.success:
                    st.success("✅ Query executed successfully!")
                    
                    if result.bindings:
                        st.info(f"📊 Found {len(result.bindings)} results")
                        
                        # Display as table
                        import pandas as pd
                        
                        # Convert bindings to DataFrame
                        data = []
                        for binding in result.bindings:
                            row = {}
                            for key, value in binding.items():
                                row[key] = value.get('value', '')
                            data.append(row)
                        
                        if data:
                            df = pd.DataFrame(data)
                            st.dataframe(df, use_container_width=True)
                            
                            # Download button
                            csv = df.to_csv(index=False)
                            st.download_button(
                                label="📥 Download as CSV",
                                data=csv,
                                file_name="sparql_results.csv",
                                mime="text/csv"
                            )
                        
                        # Raw JSON view
                        with st.expander("🔍 Raw JSON Results"):
                            st.json(result.bindings)
                    else:
                        st.warning("⚠️ No results found")
                else:
                    st.error(f"❌ SPARQL Query Failed")
                    st.code(result.error, language="text")
                    st.markdown("**Troubleshooting:**")
                    st.markdown("- Check SPARQL syntax")
                    st.markdown("- Verify GraphDB is running")
                    st.markdown("- Check repository name")
                    st.markdown("- Ensure PREFIX declarations are correct")
            
            # Clear the execute flag
            st.session_state.execute_query = None

if __name__ == "__main__":
    main()
