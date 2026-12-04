# ============================================================================
# Network Inventory Platform - AWS infrastructure (semanas 7-8 del plan)
#
# TODO: implementar en esta fase, dentro de la capa gratuita:
#   - VPC propia con subred pública
#   - Security Groups (solo 443 desde internet; 8000/9090/3000 solo desde
#     la IP del HomeLab o por la VPN)
#   - EC2 t2/t3.micro con Docker + docker compose del repo
#   - IAM role mínimo para la instancia
#   - (Opcional) Elastic IP
#
# IMPORTANTE: el escáner nmap NO se despliega aquí. Corre en el HomeLab
# y envía datos por HTTPS + API Key (evita alertas de abuso de AWS).
# ============================================================================

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "Región de AWS (elige la más cercana, p.ej. eu-south-2 para España)"
  type        = string
  default     = "eu-south-2"
}
