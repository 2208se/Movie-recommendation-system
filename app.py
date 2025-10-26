from flask import Flask, render_template, request, jsonify
from neo4j import GraphDatabase

app = Flask(__name__)

# Configuration Neo4j - ADAPTEZ CES PARAMÈTRES
URI = "bolt://localhost:7687"
AUTH = ("neo4j", "12345678")  

def get_recommendations(movie_titles, algorithm):
    try:
        with GraphDatabase.driver(URI, auth=AUTH) as driver:
            with driver.session() as session:
                if algorithm == "content_based":
                    query = """
                    MATCH (liked:Movie)-[:IN_GENRE]->(g:Genre)<-[:IN_GENRE]-(rec:Movie)
                    WHERE liked.title IN $movies AND NOT rec.title IN $movies
                    WITH rec, count(DISTINCT g) AS genre_matches
                    RETURN rec.title AS movie, genre_matches AS score
                    ORDER BY score DESC
                    LIMIT 10
                    """
                elif algorithm == "collaborative":
                    query = """
                    MATCH (liked:Movie)<-[:RATED]-(u:User)-[:RATED]->(rec:Movie)
                    WHERE liked.title IN $movies AND NOT rec.title IN $movies
                    WITH rec, count(DISTINCT u) AS user_count
                    RETURN rec.title AS movie, user_count AS score
                    ORDER BY user_count DESC
                    LIMIT 10
                    """
                elif algorithm == "gds_similarity":
                    query = """
                    MATCH (m:Movie) WHERE m.title IN $movies
                    WITH collect(m) AS liked_movies
                    UNWIND liked_movies AS liked
                    MATCH (liked)-[:IN_GENRE]->(g:Genre)<-[:IN_GENRE]-(similar:Movie)
                    WHERE NOT similar IN liked_movies
                    WITH similar, count(DISTINCT g) AS similarity_score
                    RETURN similar.title AS movie, similarity_score AS score
                    ORDER BY similarity_score DESC
                    LIMIT 10
                    """
                else:
                    query = """
                    MATCH (m:Movie) 
                    WHERE m.title IN $movies
                    RETURN m.title AS movie, 1 AS score
                    LIMIT 5
                    """
                
                result = session.run(query, movies=movie_titles)
                recommendations = [{"movie": record["movie"], "score": record["score"]} for record in result]
                return recommendations
    except Exception as e:
        print(f"Erreur Neo4j: {e}")
        return []

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Système de Recommandation de Films</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .container { max-width: 800px; margin: 0 auto; }
            input[type="text"] { width: 100%; padding: 8px; margin: 10px 0; }
            select, input[type="submit"] { padding: 10px; margin: 10px 0; }
            .recommendation { background: #f5f5f5; padding: 15px; margin: 10px 0; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎬 Système de Recommandation de Films</h1>
            <form action="/recommend" method="post">
                <label for="movies"><strong>Films que vous aimez :</strong></label><br>
                <input type="text" id="movies" name="movies" 
                       placeholder="Ex: Star Wars (1977), Toy Story (1995), Forrest Gump (1994)">
                <small>Séparez les titres par des virgules</small><br><br>
                
                <label for="algorithm"><strong>Algorithme de recommandation :</strong></label><br>
                <select id="algorithm" name="algorithm">
                    <option value="content_based">🎭 Similarité de Contenu (Genres)</option>
                    <option value="collaborative">👥 Filtrage Collaboratif</option>
                    <option value="gds_similarity">📊 Similarité GDS</option>
                </select><br><br>
                
                <input type="submit" value="🎯 Obtenir des Recommandations" style="background: #4CAF50; color: white; border: none; padding: 12px 20px;">
            </form>
        </div>
    </body>
    </html>
    '''

@app.route('/recommend', methods=['POST'])
def recommend():
    movies = [m.strip() for m in request.form['movies'].split(',') if m.strip()]
    algorithm = request.form['algorithm']
    
    if not movies:
        return "Veuillez entrer au moins un film.", 400
    
    recommendations = get_recommendations(movies, algorithm)
    
    algorithm_names = {
        "content_based": "Similarité de Contenu",
        "collaborative": "Filtrage Collaboratif", 
        "gds_similarity": "Similarité GDS"
    }
    
    return f'''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Recommandations</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; }}
            .container {{ max-width: 800px; margin: 0 auto; }}
            .back-button {{ background: #007bff; color: white; padding: 10px 15px; text-decoration: none; }}
            .recommendation {{ background: #e8f4fd; padding: 15px; margin: 10px 0; border-left: 4px solid #007bff; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎬 Recommandations de Films</h1>
            
            <div class="info">
                <p><strong>🎭 Films de référence :</strong> {', '.join(movies)}</p>
                <p><strong>⚙️ Algorithme utilisé :</strong> {algorithm_names.get(algorithm, algorithm)}</p>
            </div>
            
            <h2>📋 Films recommandés :</h2>
            {"".join(f'<div class="recommendation"><strong>{rec["movie"]}</strong> (score: {rec["score"]})</div>' for rec in recommendations)}
            
            <br>
            <a href="/" class="back-button">🔙 Nouvelle recherche</a>
        </div>
    </body>
    </html>
    '''

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)