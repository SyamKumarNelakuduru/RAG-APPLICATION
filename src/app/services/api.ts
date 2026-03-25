import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

// Request interface for /ask endpoint
export interface AskRequest {
  query: string;
  top_k: number;
}

// Retrieved chunk from the knowledge base
export interface RetrievedChunk {
  id: number;
  chunk_text: string;
  chunk_index: number;
  filename: string;
  distance: number;
}

// Response from /ask endpoint
export interface AskResponse {
  query: string;
  answer: string;
  retrieved_chunks: RetrievedChunk[];
}

@Injectable({
  providedIn: 'root'
})
export class ApiService {
  private http = inject(HttpClient);
  private baseUrl = environment.apiBaseUrl;

  getHealth() {
    return this.http.get<{ status: string }>(`${this.baseUrl}/health`);
  }

  uploadFile(file: File) {
    const formData = new FormData();
    formData.append('file', file);

    return this.http.post<{ message: string; filename: string }>(`${this.baseUrl}/upload`, formData);
  }

  askQuestion(query: string, topK: number = 5): Observable<AskResponse> {
    const request: AskRequest = {
      query,
      top_k: topK
    };

    return this.http.post<AskResponse>(`${this.baseUrl}/ask`, request);
  }
}